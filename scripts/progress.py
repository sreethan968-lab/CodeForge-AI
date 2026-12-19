"""Progress checker for the benchmark and ablation runs."""
import json
import os


def load(p):
    if not os.path.exists(p):
        return []
    return [json.loads(l) for l in open(p) if l.strip()]


b = load("evaluation/results/benchmark.jsonl")
a = load("evaluation/results/ablations.jsonl")
print(f"benchmark: {len(b)} rows, {len(set(r['question_id'] for r in b))} questions, errors: {len([r for r in b if r.get('error')])}")
print(f"ablations: {len(a)} rows, {len(set(r['question_id'] for r in a)) if a else 0} questions, errors: {len([r for r in a if r.get('error')])}")
