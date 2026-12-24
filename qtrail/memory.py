"""Durable private research notes, pre-action vectors and explicitly typed links."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import struct
import tempfile
import time

from .embedding import Encoder, DIM, normalized
from .guard import Fault, require, unsecret, pack

ROOT=Path(__file__).resolve().parent.parent/".research"
FORMAT=struct.Struct("<%df"%DIM)
KINDS={"failure":"失败","progress":"推进","open":"待解","partial":"中间步骤","incident":"运行异常"}
LINKS={"follows":"接续","resolves":"同一目标后续通过","ref":"参考过","related":"人工关联","trial":"来自本轮"}
SQL="""
CREATE TABLE IF NOT EXISTS books(id TEXT PRIMARY KEY, rev INTEGER, data BLOB, updated INTEGER);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, event TEXT UNIQUE, run TEXT, kind TEXT,
 title TEXT, structure TEXT, gap TEXT, move TEXT, outcome TEXT, scope TEXT, basis TEXT,
 evidence TEXT, stamp TEXT);
CREATE TABLE IF NOT EXISTS links(src INTEGER REFERENCES notes(id), dst INTEGER REFERENCES notes(id),
 rel TEXT, PRIMARY KEY(src,dst,rel), CHECK(src<>dst));
CREATE TABLE IF NOT EXISTS prior(id INTEGER PRIMARY KEY REFERENCES notes(id), failure TEXT);
CREATE TABLE IF NOT EXISTS vectors(model TEXT, content TEXT, v BLOB, PRIMARY KEY(model,content));
CREATE INDEX IF NOT EXISTS byrun ON notes(run,id);
CREATE INDEX IF NOT EXISTS bydst ON links(dst);
"""


def clip(s,n=900):
    raw=" ".join(str(s).split()).encode()
    return raw.decode() if len(raw)<=n else raw[:n-4].decode("utf8","ignore")+" ..."


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def _dot(x,y):
    return min(1.0,max(-1.0,sum(a*b for a,b in zip(x,y))))


class Store:
    def __init__(self,root=ROOT,encoder=None):
        self.root=Path(root)
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.notes=self.root/"notes"
        self.notes.mkdir(mode=0o700,exist_ok=True)
        self.path=self.root/"research.sqlite3"
        self.encoder=encoder or Encoder()
        self.model=self.encoder.model
        self.error=""
        with self.db() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript(SQL)

    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=5)
        try:
            c.row_factory=sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA synchronous=FULL")
            with c: yield c
        finally:c.close()

    def save(self,key,book):
        require(re.fullmatch("[a-f0-9]{24}",key))
        blob=pack(book,1_500_000)
        with self.db() as c:
            c.execute("""INSERT INTO books VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                        rev=excluded.rev,data=excluded.data,updated=excluded.updated
                        WHERE excluded.rev>=books.rev""",(key,book["revision"],blob,time.time_ns()))

    def load(self,key):
        with self.db() as c:
            row=c.execute("SELECT data FROM books WHERE id=?",(key,)).fetchone()
            return json.loads(row[0]) if row else None

    def recent(self):
        with self.db() as c:
            return [(k,json.loads(b)) for k,b in c.execute(
                "SELECT id,data FROM books ORDER BY updated DESC LIMIT 10").fetchall()][::-1]

    def get(self,i):
        with self.db() as c:
            r=c.execute("SELECT * FROM notes WHERE id=?",(i,)).fetchone()
            require(r,"未找到笔记")
            return dict(r)

    def add(self,event,run,kind,title,structure,gap,move,outcome,scope,basis,evidence=None,links=(),prior_failure=""):
        require(kind in KINDS)
        data=[clip(t,n) for t,n in zip([title,structure,gap,move,outcome,scope,basis],[240,1100,1100,720,1200,750,240])]
        require(all(data),"笔记字段不能为空")
        blob=pack(evidence or {},64000).decode()
        unsecret(" ".join(data))
        with self.db() as c:
            c.execute("""INSERT OR IGNORE INTO notes(event,run,kind,title,structure,gap,move,outcome,scope,basis,evidence,stamp)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(event,run,kind,*data,blob,datetime.now(timezone.utc).isoformat(timespec="seconds")))
            nid=c.execute("SELECT id FROM notes WHERE event=?",(event,)).fetchone()[0]
            if prior_failure:
                unsecret(prior_failure)
                c.execute("INSERT OR IGNORE INTO prior VALUES (?,?)",(nid,prior_failure))
            for j,rel in links:
                require(rel in LINKS and type(j) is int and j!=nid)
                require(c.execute("SELECT 1 FROM notes WHERE id=?",(j,)).fetchone(),"关联笔记不存在")
                c.execute("INSERT OR IGNORE INTO links VALUES(?,?,?)",(nid,j,rel))
        for j in {nid,*(j for j,_ in links)}:self.write_md(j)
        return nid

    def neighbors(self,i,k=3):
        with self.db() as c:
            return [dict(r) for r in c.execute("""SELECT n.id,n.title,n.kind,n.outcome,n.scope,l.rel,
                     CASE WHEN l.src=? THEN 'out' ELSE 'in' END AS direction FROM links l JOIN notes n
                     ON n.id=CASE WHEN l.src=? THEN l.dst ELSE l.src END
                     WHERE l.src=? OR l.dst=? ORDER BY CASE l.rel WHEN 'resolves' THEN 0 WHEN 'ref' THEN 1
                     WHEN 'related' THEN 2 WHEN 'follows' THEN 3 ELSE 4 END, abs(n.id-?),n.id LIMIT ?""",
                     (i,i,i,i,i,k))]

    def write_md(self,i):
        a=self.get(i)
        parts=["# N%06d · %s"%(i,KINDS[a["kind"]]),a["stamp"]]
        for key,label in (("title","问题"),("structure","出手前的结构"),("gap","缺失的条件或关系"),
                          ("move","尝试"),("outcome","结果与原因"),("scope","适用范围"),("basis","证据来源")):
            parts.extend(["## "+label,"    "+a[key]])
        detail=json.loads(a["evidence"]).get("alignment") if a["run"]=="alignment" else None
        if detail:
            for key,label in (("problem","原始问题"),("state","已知条件"),("goal","目标"),("diagnostic","先前失败诊断")):
                if key in detail["native"]:
                    parts.extend(["## "+label,"    "+detail["native"][key]])
            parts.extend(["## 下一项检查","    "+detail["next_check"],"## 数学视角"])
            for row in detail["views"]:
                parts.append("    "+row["field"]+" · "+row["status"]+" · "+row["requires"]+"。"+row["rule"])
            parts.append("提示词版本 "+detail["prompt_sha"])
        parts.append("## 相邻记录")
        parts.extend("- "+("→ " if r["direction"]=="out" else "← ")+LINKS[r["rel"]]+" [[N%06d]]"%r["id"]
                     for r in self.neighbors(i,-1))
        path=self.notes/("N%06d.md"%i)
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf8",dir=self.notes,delete=False) as f:
            f.write("\n\n".join(parts)+"\n")
        os.replace(f.name,path)

    def list(self,limit=50):
        with self.db() as c:
            return [dict(r) for r in c.execute("SELECT id,kind,title,gap,outcome,basis,stamp FROM notes ORDER BY id DESC LIMIT ?",(limit,))]

    def stats(self):
        with self.db() as c:
            counts=dict(c.execute("SELECT kind,count(*) FROM notes GROUP BY kind"))
            saved=c.execute("SELECT count(*) FROM vectors WHERE model=?",(self.model,)).fetchone()[0]
            sessions=c.execute("SELECT count(*) FROM books").fetchone()[0]
            pending=c.execute("""SELECT count(*) FROM notes n WHERE NOT EXISTS
                 (SELECT 1 FROM vectors v WHERE v.model=? AND v.content=n.gap) OR NOT EXISTS
                 (SELECT 1 FROM vectors v WHERE v.model=? AND v.content=n.structure) OR EXISTS
                 (SELECT 1 FROM prior p WHERE p.id=n.id AND NOT EXISTS
                  (SELECT 1 FROM vectors v WHERE v.model=? AND v.content=p.failure))""",
                  (self.model,self.model,self.model)).fetchone()[0]
            return dict(total=sum(counts.values()),counts=counts,sessions=sessions,vectors=saved,pending=pending)

    def vectors(self,texts,persist=True):
        unique=list(dict.fromkeys(texts))
        got={}
        with self.db() as c:
            for t in unique:
                row=c.execute("SELECT v FROM vectors WHERE model=? AND content=?",(self.model,t)).fetchone()
                if row:
                    require(len(row[0])==FORMAT.size,"索引数据损坏")
                    got[t]=normalized(FORMAT.unpack(row[0]))
        missing=[t for t in unique if t not in got]
        for i in range(0,len(missing),12):
            block=missing[i:i+12]
            new=self.encoder(block)
            require(len(block)==len(new))
            with self.db() as c:
                for t,v in zip(block,new):
                    got[t]=normalized(v)
                    if persist:
                        c.execute("INSERT OR IGNORE INTO vectors VALUES (?,?,?)",(self.model,t,FORMAT.pack(*got[t])))
        return [got[t] for t in texts]

    def index(self,limit=24):
        with self.db() as c:
            pending=[t[0] for t in c.execute("""SELECT content FROM
                (SELECT gap AS content FROM notes UNION SELECT structure FROM notes UNION SELECT failure FROM prior)
                EXCEPT SELECT content FROM vectors WHERE model=? LIMIT ?""",(self.model,limit))]
        try:
            self.vectors(pending)
            self.error=""
            return True
        except (Fault,OSError) as e:
            self.error=str(e) if isinstance(e,Fault) else "本地索引暂不可用。"
            return False

    def search(self,structure,gap,omit="",k=3,failure="",scorer=None,exclude_id=None):
        require(0<k<=8 and gap.strip() and structure.strip())
        if scorer is None: self.index(12)
        qg,qs=self.vectors([clip(gap,1100),clip(structure,1100)],persist=False)
        query={"gap":qg,"structure":qs}
        if failure:
            query["failure"]=self.vectors([failure],persist=False)[0]
        ranks={"progress":[],"failure":[]}
        with self.db() as c:
            for r in c.execute("""SELECT n.id,n.kind,n.title,n.structure,n.gap,n.move,n.outcome,n.scope,n.basis,
                       n.run,b.v AS vg,s.v AS vs,f.v AS vf FROM notes n
                       JOIN vectors b ON b.content=n.gap AND b.model=?
                       JOIN vectors s ON s.content=n.structure AND s.model=?
                       LEFT JOIN prior p ON p.id=n.id
                       LEFT JOIN vectors f ON f.content=p.failure AND f.model=?
                       WHERE n.run<>? AND n.kind IN ('progress','failure')""",(self.model,self.model,self.model,omit)):
                row=dict(r)
                if row["id"]==exclude_id: continue
                other={"gap":FORMAT.unpack(row.pop("vg")),"structure":FORMAT.unpack(row.pop("vs"))}
                vf=row.pop("vf")
                if vf:other["failure"]=FORMAT.unpack(vf)
                if scorer:
                    value,parts=scorer(query,other)
                    row.update(gap_cos=parts["gap"],state_cos=parts["structure"],score=value,
                               failure_cos=parts.get("failure"))
                else:
                    a,b=_dot(qg,other["gap"]),_dot(qs,other["structure"])
                    row.update(gap_cos=a,state_cos=b,score=.85*a+.15*b)
                ranks[row["kind"]].append(row)
        for kind,values in ranks.items():
            seen=set()
            ranks[kind]=[]
            for r in sorted(values,key=lambda n:(-n["score"],-n["id"])):
                sig=(r["gap"],r["move"])
                if sig in seen:continue
                seen.add(sig)
                r["neighbors"]=self.neighbors(r["id"])
                ranks[kind].append(r)
                if len(ranks[kind])>=k:break
        return ranks

    def close(self):
        if hasattr(self.encoder,"close"):self.encoder.close()
