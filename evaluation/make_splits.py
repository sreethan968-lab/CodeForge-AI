import json
import random
from pathlib import Path

from evaluation.dataset import load_questions

root = Path(__file__).resolve().parent
all_ids = [q["id"] for q in load_questions()]
preliminary = json.loads((root / "preliminary_selection.json").read_text())["question_ids"]
remaining = [qid for qid in all_ids if qid not in set(preliminary)]
rng = random.Random(20261219)
held_out = sorted(rng.sample(remaining, 20))
development = sorted([qid for qid in all_ids if qid not in set(held_out)])
payload = {
    "version": "1.0.0",
    "created_at": "2026-12-19T21:40:00Z",
    "policy": "The 30 preliminary questions and 50 remaining questions are development data used for the controlled pilot and algorithm changes. The 20 held-out questions are not used for tuning; they are evaluated once in the final Phase 6.2 run and reported separately.",
    "development": development,
    "held_out": held_out,
    "counts": {"development": len(development), "held_out": len(held_out), "total": len(all_ids)},
}
(root / "splits.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print("development", len(development), "held_out", len(held_out))
print("held_out", held_out)