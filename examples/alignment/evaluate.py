"""Small development check. No test answers, diagnoses or domains given to analyze()."""
import json
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from qtrail.alignment import analyze, embed, score
from qtrail.memory import Store, _dot


def experiment(store, data):
    # Cases are an existing manually annotated library, held fixed for every query.
    library={c["id"]:embed(store,{"gap":c["obstacle"],"structure":c["title"]}) for c in data["cases"]}
    # Second condition mirrors saving an automatically classified note without a human label.
    history={c["id"]:analyze(store,c["title"]) for c in data["cases"]}
    auto={k:embed(store,r["inputs"]) for k,r in history.items()}
    results=[]
    for item in data["queries"]:
        raw=item["text"]
        result=analyze(store,raw)
        query=embed(store,result["inputs"])
        v=store.vectors([raw],persist=False)[0]
        metrics={"raw":{}, "gap":{}, "combined":{}, "both_auto":{}}
        for key,note in library.items():
            metrics["raw"][key]=_dot(v,note["structure"])
            metrics["gap"][key]=_dot(query["gap"],note["gap"])
            metrics["combined"][key]=score(query,note)[0]
            metrics["both_auto"][key]=score(query,auto[key])[0]
        ranked={k:sorted(d,key=lambda x:-d[x]) for k,d in metrics.items()}
        expected=item["expected"]
        print(result["frame"],result["model_vote"],result["review"],expected,
              *(v[0] for v in ranked.values()),flush=True)
        results.append(dict(text=raw,expected=expected,ranked=ranked,
                            cosines=metrics,alignment=result))
    summary={k:{"top1":sum(r["expected"]==r["ranked"][k][0] for r in results),
                "top3":sum(r["expected"] in r["ranked"][k][:3] for r in results)}
             for k in ("raw","gap","combined","both_auto")}
    return dict(scope="6 handcrafted development queries, not independent validation. Fixed human history for gap and combined. Both_auto uses titles only on the history side.",
                summary=summary,history=history,queries=results)


if __name__=="__main__":
    data=json.loads((ROOT/"examples/memory/contrast.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(root=tmp)
        try:
            output=experiment(store,data)
            print(output["summary"])
            Path(__file__).with_name("results.json").write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n")
        finally:
            store.close()
