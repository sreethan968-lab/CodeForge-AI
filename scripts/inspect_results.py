"""Inspect pilot results: validate real inference, metrics, and abstention."""
import json
import sys
from collections import defaultdict
sys.path.insert(0, ".")

RESULTS = "evaluation/results/benchmark.jsonl"

rows = []
with open(RESULTS, encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if line:
            rows.append(json.loads(line))

print(f"total rows: {len(rows)}")
errors = [r for r in rows if r.get("error")]
print(f"rows with errors: {len(errors)}")
for e in errors[:5]:
    print("  ERR:", e["question_id"], e["architecture"], e["error"][:120])

# Verify answers are non-empty for non-error rows (real inference, not mocked)
no_answer = [r for r in rows if not r.get("error") and not (r.get("answer") or "").strip() and r["architecture"] != "llm_only"]
print(f"non-llm rows with empty answer: {len(no_answer)}")

print("\n--- Per-architecture summary (pilot) ---")
by_arch = defaultdict(list)
for r in rows:
    by_arch[r["architecture"]].append(r)

for arch, rs in by_arch.items():
    n = len(rs)
    abstained = sum(1 for r in rs if r.get("abstained"))
    with_retrieval = sum(1 for r in rs if r.get("retrieval_mode") not in (None, "none"))
    avg_retrieval_ms = sum(r.get("retrieval_ms") or 0 for r in rs) / n
    avg_generation_ms = sum(r.get("generation_ms") or 0 for r in rs) / n
    avg_tokens = sum(r.get("total_tokens") or 0 for r in rs) / n
    avg_recall = sum(r.get("recall_at_k") or 0 for r in rs) / n
    avg_cit_prec = sum(r.get("citation_precision") or 0 for r in rs) / n
    avg_ref_recall = sum(r.get("reference_recall") or 0 for r in rs) / n
    unsupported = sum(r.get("claims_unsupported") or 0 for r in rs)
    total_claims = sum(r.get("claims_total") or 0 for r in rs)
    print(f"\n{arch}: n={n}")
    print(f"  abstained={abstained} with_retrieval={with_retrieval}")
    print(f"  avg retrieval_ms={avg_retrieval_ms:.0f} gen_ms={avg_generation_ms:.0f} tokens={avg_tokens:.0f}")
    print(f"  avg recall@k={avg_recall:.3f} citation_precision={avg_cit_prec:.3f} reference_recall={avg_ref_recall:.3f}")
    print(f"  claims: unsupported={unsupported}/{total_claims}")

print("\n--- Abstention on unanswerable (nx/am) questions ---")
for r in rows:
    if r.get("abstain_expected"):
        print(f"  {r['question_id']} {r['architecture']}: abstained={r.get('abstained')} correct={r.get('abstention_correct')}")
