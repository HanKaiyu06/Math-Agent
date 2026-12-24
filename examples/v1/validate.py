"""Disposable real browser-protocol runs, a server restart, and independent Lean replay."""
from pathlib import Path
import io
import json
import os
import subprocess
import sys
import tempfile
from zipfile import ZipFile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
lean_bin=ROOT/".toolchains/lean-4.37.1-darwin_aarch64/bin"
if lean_bin.is_dir():os.environ["PATH"]=str(lean_bin)+os.pathsep+os.environ["PATH"]
from qtrail import campaign,leancheck
from qtrail.memory import Store
from tests.http_flow import Client

def run():
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        for topic in ("poly","erdos"):
            def start():
                cl=Client(tcp=True)
                cl.app.notebook=Store(tmp)
                return cl
            c=start()
            try:
                job=dict(op="begin",topic=topic,backend="local",problem="",left="(x+1)^2",right="x^2+2*x+1",steps=1,minutes=10)
                status,headers,_=c.post("/research",**job)
                assert status==303
                endpoint=headers["Location"]
                key=endpoint[10:]
                def wait():
                    worker=c.app.research.worker
                    worker.join(300)
                    assert not worker.is_alive()
                    return c.app.research.get(key)
                s=wait()
                assert s["status"] in ("limit","checked"),s["message"]
                c.close()
                c=start()
                assert c.get(endpoint)[0]==200
                while s["status"]=="limit" and s["seq"]<50:
                    print(topic,"resume",s["seq"],flush=True)
                    assert c.post("/research",op="resume",id=key,revision=s["revision"],extra=12,guidance="")[0]==303
                    s=wait()
                assert s["status"]==("checked" if topic=="poly" else "bounded"),(s["status"],s["message"])
                if topic=="erdos":
                    assert s["bound"]==10000 and len(s["verified_pairs"])==6 and not s["unverified_pairs"]
                code,_,archive=c.get(endpoint+"/export")
                assert code==200
                with ZipFile(io.BytesIO(archive)) as z:
                    assert z.testzip() is None
                    turns=json.loads(z.read("research.json"))["steps"]
                    assert len(turns)==s["seq"]
                    assert all(not t["request"]["warning"] for t in turns)
                    names=[n for n in z.namelist() if n.endswith(".lean")]
                    assert len(names)==(1 if topic=="poly" else 6)
                    for name in names:
                        path=Path(tmp)/name
                        path.write_bytes(z.read(name))
                        proc=subprocess.run([leancheck.binary(),name],cwd=tmp,capture_output=True,timeout=18)
                        assert proc.returncode==0
                        deps=leancheck.classify(proc.stdout.decode(),"agentGoal")
                        assert deps is not None and not deps["sorryAx"] and not deps["custom_or_unknown"]
                        turn=turns[int(name[6:9])-1]
                        assert deps==turn["evidence"]["dependencies"]["agentGoal"]
                stats=c.app.notebook.stats()
                assert stats["pending"]==0
                entry={"topic":topic,"status":s["status"],"steps":s["seq"],"active_seconds":round(s["spent"],2),
                       "notes_after":stats,"verified_pairs":s["verified_pairs"],"replayed":len(names),
                       "trace":[{"seq":r["seq"],"action":r["decision"]["action"],"result":r["outcome"],
                                 "kind":r["kind"],"references":[k["id"] for k in r["request"]["matches"]],
                                 "evidence":r["evidence"]} for r in turns]}
                results.append(entry)
                print(topic,"OK",entry["steps"],entry["replayed"],stats,flush=True)
            finally:c.close()
    (ROOT/"evidence/research-1.0.json").write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n")
if __name__=="__main__":run()
