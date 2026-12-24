"""Extra transfer probes. No training, no answer or expected category in model input."""
import json
from pathlib import Path
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from qtrail.alignment import analyze, embed, score
from qtrail.memory import Store, _dot

def main():
    tasks=json.loads(Path(__file__).with_name("heldout.json").read_text())
    cases=json.loads((ROOT/"examples/memory/contrast.json").read_text())["cases"]
    with tempfile.TemporaryDirectory() as temp:
        store=Store(temp)
        results=[]
        try:
            library={c["id"]:embed(store,dict(gap=c["obstacle"],structure=c["title"])) for c in cases}
            for expected,text in tasks:
                response=analyze(store,text)
                v=embed(store,response["inputs"])
                original=store.vectors([text],persist=False)[0]
                raw=sorted(library,key=lambda k:-_dot(original,library[k]["structure"]))
                ranked=sorted(library,key=lambda k:-score(v,library[k])[0])
                results.append(dict(text=text,expected=expected,raw=raw,aligned=ranked,
                                    schema=response["frame"],prompt_sha=response["prompt_sha"]))
                print(len(results),expected,raw[0],ranked[0],response["frame"],flush=True)
        finally:store.close()
    summary={k:{"top1":sum(r["expected"]==r[k][0] for r in results),
                "top3":sum(r["expected"] in r[k][:3] for r in results)} for k in ("raw","aligned")}
    print(summary)
    Path(__file__).with_name("evaluation.json").write_text(json.dumps(
        dict(scope="Twelve additional synthetic prompts with six existing human notes. No inference of general efficacy.",
             summary=summary,results=results),ensure_ascii=False,indent=2))
if __name__=="__main__":main()
