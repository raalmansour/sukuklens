"""Evaluate sparse retrieval and deterministic extraction. No LLM calls."""
from pathlib import Path
import json
import csv
from sukuklens.core import DocumentIndex, parse_pdf, normalize

ROOT=Path(__file__).parent
def evaluate():
    cases=json.loads((ROOT/"examples/benchmark.json").read_text(encoding="utf-8"))
    indexes={p.name:DocumentIndex(parse_pdf(p.read_bytes()),p.name) for p in (ROOT/"examples").glob("*.pdf")}
    rows=[]
    for c in cases:
        idx=indexes[c["document"]]
        base=idx.retrieve(c["question"],3,hybrid=False)
        result=idx.ask(c["question"],3)
        expected=c["expected_page"]
        def rank(hits):
            return next((i+1 for i,h in enumerate(hits) if h["page"]==expected),0) if expected else 0
        base_rank, improved_rank=rank(base),rank(result["hits"])
        correct=(result["status"]=="answered" and normalize(result["answer"])==normalize(c["expected_answer"])) if c["answerable"] else result["status"]=="not_found"
        rows.append({**c,"baseline_rank":base_rank,"hybrid_rank":improved_rank,"answer_status":result["status"],"actual_answer":result["answer"],"correct":correct})
    positive=[r for r in rows if r["answerable"]]; negative=[r for r in rows if not r["answerable"]]
    def metrics(key):
        return {"hit_at_3":round(sum(bool(r[key]) for r in positive)/len(positive),4),
                "mrr_at_3":round(sum(1/r[key] if r[key] else 0 for r in positive)/len(positive),4)}
    summary={"dataset":"Three fictional PDFs; templated benchmark, not independent real-world validation",
             "questions":len(rows),"answerable":len(positive),"unanswerable":len(negative),
             "word_tfidf":metrics("baseline_rank"),"hybrid_tfidf":metrics("hybrid_rank"),
             "exact_match_answerable":round(sum(r["correct"] for r in positive)/len(positive),4),
             "abstention_accuracy":round(sum(r["correct"] for r in negative)/len(negative),4),
             "llm_evaluated":False}
    out=ROOT/"results";out.mkdir(exist_ok=True)
    (out/"metrics.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    with (out/"question_results.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps(summary,indent=2))
    return summary

if __name__=="__main__":evaluate()
