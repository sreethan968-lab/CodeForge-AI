"""Hallucination / claim-verification detection evaluation (Phase 6 §4).

Evaluates the deterministic claim-verification engine independently against
manually labelled examples: supported claims, contradicted claims, and
claims with insufficient evidence. Produces a confusion matrix with false
positives/negatives and documents failure cases.

This evaluates the VERIFIER alone (not end-to-end LLM accuracy). A valid
citation is not equated with factual correctness: the verifier checks
existence/support, and here we label the ground-truth factuality of each
claim independently.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.claim_verification import verify_claims  # noqa: E402
from app.services.repository_service import WORKSPACE  # noqa: E402

# Manually labelled verification examples.
# Each claim uses the verifier's schema: {type, text, path, name, kind} for
# symbol claims or {type, text, path, start_line, end_line} for line_range.
# "label" is the INDEPENDENT ground-truth factuality (supported/contradicted/
# insufficient_evidence); the verifier's classification is compared to it and
# disagreements are reported as false positives/negatives.
#
# A valid citation is not equated with factual correctness: the verifier checks
# existence/support, and here factuality is labelled independently.

def _sym(path: str, name: str, kind: str = "function") -> dict:
    return {"type": "symbol", "text": f"{name} is defined in {path}", "path": path, "name": name, "kind": kind}


def _line(path: str, line: int) -> dict:
    return {"type": "line_range", "text": f"See {path}:{line}", "path": path, "start_line": line, "end_line": line}


def _file(path: str) -> dict:
    return {"type": "file_path", "text": f"{path} exists in the repository", "path": path}


def _behavior(text: str) -> dict:
    # Behavioral claims cannot be proven by static inspection -> insufficient_evidence.
    return {"type": "behavior", "text": text}


LABELLED_CLAIMS: list[dict] = [
    # --- supported (real symbols/files/lines exist) ---
    {"claim": _sym("fastapi/routing.py", "APIRoute", "class"), "label": "supported", "note": "APIRoute class exists in routing.py"},
    {"claim": _sym("fastapi/params.py", "Query", "class"), "label": "supported", "note": "Query class exists in params.py"},
    {"claim": _sym("fastapi/dependencies/utils.py", "solve_dependencies", "function"), "label": "supported", "note": "solve_dependencies exists in dependencies/utils.py"},
    {"claim": _sym("fastapi/security/oauth2.py", "OAuth2PasswordRequestForm", "class"), "label": "supported", "note": "OAuth2PasswordRequestForm exists in oauth2.py"},
    {"claim": _sym("fastapi/security/api_key.py", "APIKeyHeader", "class"), "label": "supported", "note": "APIKeyHeader exists in api_key.py"},
    {"claim": _sym("fastapi/concurrency.py", "contextmanager_in_threadpool", "function"), "label": "supported", "note": "contextmanager_in_threadpool exists in concurrency.py"},
    {"claim": _sym("fastapi/datastructures.py", "UploadFile", "class"), "label": "supported", "note": "UploadFile exists in datastructures.py"},
    {"claim": _sym("fastapi/encoders.py", "jsonable_encoder", "function"), "label": "supported", "note": "jsonable_encoder exists in encoders.py"},
    {"claim": _sym("fastapi/exception_handlers.py", "http_exception_handler", "function"), "label": "supported", "note": "http_exception_handler exists in exception_handlers.py"},
    {"claim": _sym("fastapi/applications.py", "FastAPI", "class"), "label": "supported", "note": "FastAPI class exists in applications.py"},
    {"claim": _line("fastapi/routing.py", 1), "label": "supported", "note": "routing.py line 1 exists"},
    {"claim": _file("fastapi/routing.py"), "label": "supported", "note": "routing.py exists"},

    # --- contradicted (claim asserts something false: not-found symbol/file/line) ---
    {"claim": _sym("fastapi/routing.py", "this_symbol_does_not_exist", "function"), "label": "contradicted", "note": "symbol does not exist in routing.py"},
    {"claim": _sym("fastapi/params.py", "not_a_real_param", "function"), "label": "contradicted", "note": "symbol does not exist in params.py"},
    {"claim": _sym("fastapi/security/api_key.py", "OAuth2PasswordBearer", "class"), "label": "contradicted", "note": "OAuth2PasswordBearer lives in oauth2.py, not api_key.py"},
    {"claim": _line("fastapi/routing.py", 999999), "label": "contradicted", "note": "line beyond file length does not exist"},
    {"claim": _file("fastapi/fake_module.py"), "label": "contradicted", "note": "module does not exist"},

    # --- insufficient_evidence (behavioral, not statically provable) ---
    {"claim": _behavior("The application is fast and scalable"), "label": "insufficient_evidence", "note": "performance claim not provable from static source"},
    {"claim": _behavior("This dependency improves runtime by 40%"), "label": "insufficient_evidence", "note": "unverifiable performance claim"},
    {"claim": _behavior("The code is bug-free"), "label": "insufficient_evidence", "note": "absence-of-bugs not provable statically"},
]


def evaluate_verifier(repository_id: str, repository_path: Path) -> dict:
    """Run the verifier over labelled claims and compute a confusion matrix."""
    from app.services.file_storage import list_files

    files = list_files(repository_id)

    # Group claims by label to compute per-class detection.
    results: list[dict[str, Any]] = []
    for item in LABELLED_CLAIMS:
        claim = item["claim"]
        # Build a claims list acceptable to verify_claims (single claim).
        reports = verify_claims(
            repository_id=repository_id,
            repository_path=repository_path,
            indexed_files=files,
            claims=[claim],
        )
        # Determine the verifier's classification for this claim.
        detected = None
        if hasattr(reports, "results") and reports.results:
            detected = reports.results[0].classification
        results.append({
            "claim": claim,
            "label": item["label"],
            "note": item.get("note"),
            "detected": detected,
        })

    # Confusion matrix over labels vs detections.
    labels = ["supported", "contradicted", "insufficient_evidence"]
    matrix = {truth: {pred: 0 for pred in labels} for truth in labels}
    for r in results:
        truth = r["label"]
        pred = r.get("detected") or "insufficient_evidence"
        if pred not in matrix[truth]:
            pred = "insufficient_evidence"
        matrix[truth][pred] += 1

    # Derived metrics (macro over the three classes, positive = each label).
    def prf(t: str) -> dict[str, float]:
        tp = matrix[t][t]
        fp = sum(matrix[other][t] for other in labels if other != t)
        fn = sum(matrix[t][other] for other in labels if other != t)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4), "tp": tp, "fp": fp, "fn": fn}

    per_class = {t: prf(t) for t in labels}
    macro = {
        "precision": round(sum(per_class[t]["precision"] for t in labels) / len(labels), 4),
        "recall": round(sum(per_class[t]["recall"] for t in labels) / len(labels), 4),
        "f1": round(sum(per_class[t]["f1"] for t in labels) / len(labels), 4),
    }

    failures = [
        {"claim": r["claim"], "label": r["label"], "detected": r.get("detected"), "note": r.get("note")}
        for r in results
        if r.get("detected") != r["label"]
    ]

    return {
        "repository_id": repository_id,
        "n_examples": len(results),
        "confusion_matrix": matrix,
        "per_class": per_class,
        "macro": macro,
        "failures": failures,
        "label_distribution": {lab: sum(1 for r in results if r["label"] == lab) for lab in labels},
    }


def main() -> int:
    # fastapi repo
    from evaluation.dataset import REPOSITORIES

    repo = REPOSITORIES["fastapi"]
    repository_id = repo["id"]
    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        print(f"Repository not available: {repository_path}")
        return 1

    report = evaluate_verifier(repository_id, repository_path)
    out = Path(__file__).resolve().parent / "results" / "hallucination_verifier.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(f"Examples: {report['n_examples']}")
    print(f"Label distribution: {report['label_distribution']}")
    print(f"Confusion matrix (rows=true, cols=detected):")
    for truth, row in report["confusion_matrix"].items():
        print(f"  {truth:24} {row}")
    print(f"Macro P/R/F1: {report['macro']}")
    print(f"Failures: {len(report['failures'])}")
    for f in report["failures"]:
        print(f"  - label={f['label']} detected={f['detected']} claim={f['claim']}")
    print(f"\nSaved: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
