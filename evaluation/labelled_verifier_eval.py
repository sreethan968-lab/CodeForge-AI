"""Expanded labelled verifier evaluation (Phase 6.1).

Builds a larger independent labelled set for the deterministic claim verifier:
positive file/symbol/line/snippet/import claims, negative missing-file/missing-symbol/out-of-range-line/stale-revision claims, and behavioural claims that static inspection cannot prove.

Labels are derived from the frozen indexed snapshot and source files (not by
calling the verifier), except the hand-written behavioural claims. The existing
20-example sanity set is kept in the dev split; generated claims are split
deterministically into dev and held-out. No threshold or blocking behavior is
tuned on either split.

Outputs ``evaluation/results/hallucination_verifier.json`` with overall,
dev, and held-out confusion matrices, per-class precision/recall/F1, failures,
and label/blocking distributions.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.dataset import REPOSITORIES  # noqa: E402
from evaluation.hallucination_eval import LABELLED_CLAIMS  # noqa: E402
from app.services import symbol_storage  # noqa: E402
from app.services.claim_verification import verify_claims  # noqa: E402
from app.services.file_reader import read_file_content  # noqa: E402
from app.services.file_storage import list_files  # noqa: E402
from app.services.repository_service import WORKSPACE  # noqa: E402

LABELS = ("supported", "contradicted", "insufficient_evidence")
SEED = 20261220
BEHAVIOURAL_REPO = "general"


def _claim(
    claim_type: str,
    text: str,
    repo: str,
    label: str,
    **fields: Any,
) -> dict[str, Any]:
    claim: dict[str, Any] = {
        "type": claim_type,
        "text": text,
        "_repo": repo,
        "_label": label,
    }
    claim.update(fields)
    return claim


def _sym(
    path: str,
    name: str,
    kind: str = "function",
    parent: str | None = None,
    repo: str = "fastapi",
    label: str = "supported",
) -> dict[str, Any]:
    claim: dict[str, Any] = {
        "type": "symbol",
        "text": f"{name} is defined in {path}",
        "path": path,
        "name": name,
        "kind": kind,
        "_repo": repo,
        "_label": label,
    }
    if parent:
        claim["parent_name"] = parent
    return claim


def _line(path: str, start: int, end: int | None = None, repo: str = "fastapi", label: str = "supported") -> dict[str, Any]:
    return _claim(
        "line_range",
        f"See {path}:{start}",
        repo,
        label,
        path=path,
        start_line=start,
        end_line=end if end is not None else start,
    )


def _file(path: str, repo: str = "fastapi", label: str = "supported") -> dict[str, Any]:
    return _claim("file_path", f"{path} exists in the repository", repo, label, path=path)


def _behavior(text: str, repo: str = BEHAVIOURAL_REPO) -> dict[str, Any]:
    return _claim("behavior", text, repo, "insufficient_evidence")


def _import(module: str, name: str | None, repo: str = "fastapi", label: str = "supported") -> dict[str, Any]:
    claim: dict[str, Any] = {
        "type": "import",
        "text": f"from {module} import {name or '*'}",
        "module": module,
        "_repo": repo,
        "_label": label,
    }
    if name:
        claim["name"] = name
    return claim


def _snippet(path: str, snippet: str, repo: str = "fastapi", label: str = "supported") -> dict[str, Any]:
    return _claim("snippet", f"Quoted from {path}", repo, label, path=path, snippet=snippet)


def _revision(path: str, object_id: str, repo: str = "fastapi", label: str = "contradicted") -> dict[str, Any]:
    return _claim("revision", f"{path} has object_id {object_id}", repo, label, path=path, object_id=object_id)


def _repo_inputs(repository_id: str) -> tuple[Path, list[Any]]:
    repo_key = next(
        (key for key, value in REPOSITORIES.items() if value["id"] == repository_id),
        None,
    )
    if repo_key is None:
        raise SystemExit(f"Unknown repository id: {repository_id}")
    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise SystemExit(f"Repository not available: {repository_path}")
    return repository_path, list_files(repository_id)


def _repo_key_for_path(path: str) -> str | None:
    if path.startswith("fastapi/"):
        return "fastapi"
    if path.startswith("app/") or path.startswith("frontend/"):
        return "codeforge_ai"
    return None


def _sample_symbols(repository_id: str, count: int, seed: int) -> list[dict[str, Any]]:
    symbols = symbol_storage.find_symbols(repository_id=repository_id)
    python_symbols = [
        symbol
        for symbol in symbols
        if symbol.path.lower().endswith(".py")
        and symbol.kind in {"function", "class", "method"}
    ]
    rng = random.Random(seed)
    rng.shuffle(python_symbols)
    claims: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str | None]] = set()
    for symbol in python_symbols:
        key = (symbol.path, symbol.name, symbol.parent_name)
        if key in seen:
            continue
        seen.add(key)
        claims.append(
            _sym(
                symbol.path,
                symbol.name,
                symbol.kind,
                symbol.parent_name,
                repo="fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai",
                label="supported",
            )
        )
        if len(claims) >= count:
            break
    return claims


def _sample_files(repository_id: str, count: int, seed: int) -> list[dict[str, Any]]:
    files = [file for file in list_files(repository_id) if file.path.lower().endswith(".py")]
    rng = random.Random(seed + 1)
    rng.shuffle(files)
    repo = "fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai"
    return [_file(file.path, repo=repo, label="supported") for file in files[:count]]


def _sample_lines(
    repository_id: str, files: list[Any], count: int, seed: int
) -> list[dict[str, Any]]:
    rng = random.Random(seed + 2)
    repo = "fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai"
    claims: list[dict[str, Any]] = []
    for file in rng.sample(files, min(count, len(files))):
        structure = symbol_storage.get_file_structure(repository_id, file.path)
        if structure is None or structure.status != "parsed":
            continue
        try:
            content = read_file_content(WORKSPACE / repository_id, file)
        except (ValueError, OSError):
            continue
        line_count = len(content.content.splitlines())
        if line_count <= 0:
            continue
        start = rng.randint(1, min(line_count, 500))
        end = min(line_count, start + rng.randint(0, min(20, line_count - start)))
        claims.append(_line(file.path, start, end, repo=repo, label="supported"))
    return claims


def _sample_snippets(repository_id: str, files: list[Any], count: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed + 3)
    repo = "fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai"
    claims: list[dict[str, Any]] = []
    for file in rng.sample(files, min(count, len(files))):
        try:
            content = read_file_content(WORKSPACE / repository_id, file)
        except (ValueError, OSError):
            continue
        lines = content.content.splitlines()
        if len(lines) < 3:
            continue
        start = rng.randint(1, len(lines) - 2)
        snippet = "\n".join(lines[start - 1 : start + 2])
        claims.append(_snippet(file.path, snippet, repo=repo, label="supported"))
    return claims


def _parsed_python_files(repository_id: str, files: list[Any]) -> list[Any]:
    parsed: list[Any] = []
    for file in files:
        if not file.path.lower().endswith(".py"):
            continue
        structure = symbol_storage.get_file_structure(repository_id, file.path)
        if structure is not None and structure.status == "parsed":
            parsed.append(file)
    return parsed


def _negative_symbols(repository_id: str, files: list[Any], count: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed + 4)
    parsed_files = _parsed_python_files(repository_id, files)
    if not parsed_files:
        return []
    repo = "fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai"
    claims: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    for _ in range(count * 6):
        if len(claims) >= count:
            break
        file = rng.choice(parsed_files)
        if file.path in seen_paths and len(seen_paths) >= min(count, 6):
            continue
        seen_paths.add(file.path)
        name = f"missing_symbol_{rng.randint(1000, 9999)}"
        if symbol_storage.find_symbols(repository_id=repository_id, path=file.path, name=name):
            continue
        claims.append(_sym(file.path, name, "function", repo=repo, label="contradicted"))

    all_symbols = symbol_storage.find_symbols(repository_id=repository_id)
    by_path: dict[str, list[Any]] = {}
    for symbol in all_symbols:
        if symbol.path.lower().endswith(".py") and symbol.kind in {"function", "class", "method"}:
            by_path.setdefault(symbol.path, []).append(symbol)
    candidates = [
        (source_path, target_path, symbol.name, symbol.kind, symbol.parent_name)
        for source_path, symbols in by_path.items()
        for target_path in by_path
        if target_path != source_path
        for symbol in symbols[:20]
    ]
    rng.shuffle(candidates)
    for _source_path, target_path, name, kind, parent in candidates[
        : max(0, count - len(claims))
    ]:
        if symbol_storage.find_symbols(
            repository_id=repository_id,
            path=target_path,
            name=name,
            kind=kind,
            parent_name=parent,
        ):
            continue
        claims.append(_sym(target_path, name, kind, parent, repo=repo, label="contradicted"))
    return claims[:count]


def _negative_files(repository_id: str, count: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed + 5)
    repo = "fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai"
    prefix = "fastapi/" if repo == "fastapi" else "app/"
    return [
        _file(f"{prefix}no_such_file_{rng.randint(100000, 999999)}.py", repo=repo, label="contradicted")
        for _ in range(count)
    ]


def _negative_lines(repository_id: str, files: list[Any], count: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed + 6)
    parsed_files = _parsed_python_files(repository_id, files)
    repo = "fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai"
    claims: list[dict[str, Any]] = []
    for file in rng.sample(parsed_files, min(count, len(parsed_files))):
        try:
            content = read_file_content(WORKSPACE / repository_id, file)
        except (ValueError, OSError):
            continue
        line_count = len(content.content.splitlines())
        overshoot = rng.randint(1, 500)
        claims.append(_line(file.path, line_count + overshoot, line_count + overshoot, repo=repo, label="contradicted"))
    return claims[:count]


def _negative_revisions(repository_id: str, files: list[Any], count: int, seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed + 7)
    repo = "fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai"
    claims: list[dict[str, Any]] = []
    for file in rng.sample(files, min(count, len(files))):
        claims.append(_revision(file.path, "0" * 64, repo=repo, label="contradicted"))
    return claims[:count]


def _negative_imports(repository_id: str, files: list[Any], count: int, seed: int) -> list[dict[str, Any]]:
    """Existing repo modules with a name they do not export (contradicted)."""
    rng = random.Random(seed + 8)
    repo = "fastapi" if repository_id == REPOSITORIES["fastapi"]["id"] else "codeforge_ai"
    module_files = [file for file in files if file.path.lower().endswith(".py")]
    claims: list[dict[str, Any]] = []
    for file in rng.sample(module_files, min(count, len(module_files))):
        module = file.path[:-3].replace("/", ".") if file.path.endswith(".py") else file.path
        if module.endswith(".__init__"):
            module = module[: -len(".__init__")]
        name = f"not_exported_{rng.randint(1000, 9999)}"
        if symbol_storage.find_symbols(repository_id=repository_id, path=file.path, name=name):
            continue
        claims.append(_import(module, name, repo=repo, label="contradicted"))
    return claims[:count]


def _behavioural_claims() -> list[dict[str, Any]]:
    return [
        _behavior("The application is fast and scalable"),
        _behavior("This dependency improves runtime by 40%"),
        _behavior("The code is bug-free"),
        _behavior("The API returns responses in under 10 ms under production load"),
        _behavior("The implementation is memory-efficient for large inputs"),
        _behavior("The dependency reduces onboarding time for new developers"),
        _behavior("The service is highly available at all times"),
        _behavior("The code has no security vulnerabilities"),
        _behavior("The approach is the fastest possible implementation"),
        _behavior("The library scales linearly to millions of users"),
    ]


def _build_claims() -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    seen: set[tuple[object, ...]] = set()

    def key(claim: dict[str, Any]) -> tuple[object, ...]:
        return (
            claim.get("type"),
            claim.get("path"),
            claim.get("name"),
            claim.get("parent_name"),
            claim.get("module"),
            claim.get("start_line"),
            claim.get("end_line"),
            str(claim.get("snippet") or "")[:200],
            claim.get("_repo"),
            claim.get("_label"),
            claim.get("text"),
        )

    def add(claim: dict[str, Any] | list[dict[str, Any]]) -> None:
        items = claim if isinstance(claim, list) else [claim]
        for item in items:
            item["_id"] = f"claim-{len(claims) + 1}"
            claim_key = key(item)
            if claim_key in seen:
                continue
            seen.add(claim_key)
            claims.append(item)

    for item in LABELLED_CLAIMS:
        claim = dict(item["claim"])
        repo = _repo_key_for_path(str(claim.get("path") or ""))
        if claim.get("type") == "behavior":
            repo = BEHAVIOURAL_REPO
        elif repo is None:
            repo = "fastapi"
        claim["_repo"] = repo
        claim["_label"] = item["label"]
        claim["_hand_labelled"] = True
        add(claim)

    for repo_key, repo in REPOSITORIES.items():
        repository_id = repo["id"]
        repository_path, files = _repo_inputs(repository_id)
        python_files = [file for file in files if file.path.lower().endswith(".py")]
        if not python_files:
            continue
        add(_sample_symbols(repository_id, 30, SEED + hash(repo_key) % 1000))
        add(_sample_files(repository_id, 5, SEED + hash(repo_key) % 1000))
        add(_sample_lines(repository_id, python_files, 5, SEED + hash(repo_key) % 1000))
        add(_sample_snippets(repository_id, python_files, 5, SEED + hash(repo_key) % 1000))
        add(_negative_symbols(repository_id, python_files, 10, SEED + hash(repo_key) % 1000))
        add(_negative_files(repository_id, 3, SEED + hash(repo_key) % 1000))
        add(_negative_lines(repository_id, python_files, 3, SEED + hash(repo_key) % 1000))
        add(_negative_revisions(repository_id, python_files, 2, SEED + hash(repo_key) % 1000))
        add(_negative_imports(repository_id, python_files, 2, SEED + hash(repo_key) % 1000))

    for claim in _behavioural_claims():
        add(claim)

    return claims


def _split(claims: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    hand = [claim for claim in claims if claim.get("_hand_labelled")]
    generated = [claim for claim in claims if not claim.get("_hand_labelled")]
    rng = random.Random(SEED + 99)
    rng.shuffle(generated)
    midpoint = len(generated) // 2
    return {
        "dev": hand + generated[:midpoint],
        "held_out": generated[midpoint:],
    }


def _evaluate(
    claim: dict[str, Any],
    repository_id: str,
    repository_path: Path,
    indexed_files: list[Any],
) -> dict[str, Any]:
    claim_payload = {key: value for key, value in claim.items() if not key.startswith("_")}
    reports = verify_claims(
        repository_id=repository_id,
        repository_path=repository_path,
        indexed_files=indexed_files,
        claims=[claim_payload],
    )
    result = reports.results[0] if reports.results else None
    return {
        "claim_id": claim.get("_id"),
        "claim": claim_payload,
        "label": claim["_label"],
        "detected": result.classification if result else "insufficient_evidence",
        "blocking": result.blocking if result else None,
        "reason": (result.reason[:500] if result else ""),
    }


def _metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    matrix = {truth: {pred: 0 for pred in LABELS} for truth in LABELS}
    for result in results:
        truth = result["label"]
        pred = result["detected"] if result["detected"] in LABELS else "insufficient_evidence"
        matrix[truth][pred] += 1

    def prf(label: str) -> dict[str, float]:
        tp = matrix[label][label]
        fp = sum(matrix[other][label] for other in LABELS if other != label)
        fn = sum(matrix[label][other] for other in LABELS if other != label)
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
        return {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "tp": tp,
            "fp": fp,
            "fn": fn,
        }

    per_class = {label: prf(label) for label in LABELS}
    macro = {
        "precision": round(sum(per_class[label]["precision"] for label in LABELS) / len(LABELS), 4),
        "recall": round(sum(per_class[label]["recall"] for label in LABELS) / len(LABELS), 4),
        "f1": round(sum(per_class[label]["f1"] for label in LABELS) / len(LABELS), 4),
    }
    failures = [
        {
            "claim": result["claim"],
            "label": result["label"],
            "detected": result["detected"],
            "blocking": result["blocking"],
            "reason": result["reason"],
        }
        for result in results
        if result["detected"] != result["label"]
    ]
    return {
        "n_examples": len(results),
        "confusion_matrix": matrix,
        "per_class": per_class,
        "macro": macro,
        "failures": failures,
        "label_distribution": dict(sorted(Counter(result["label"] for result in results).items())),
        "blocking_distribution": dict(sorted(Counter(str(result["blocking"]) for result in results).items())),
    }


def main() -> int:
    claims = _build_claims()
    # Tag the original 20 hand-labelled examples for the dev split.
    hand_texts = {item["claim"].get("text") for item in LABELLED_CLAIMS}
    for claim in claims:
        if claim.get("text") in hand_texts and claim.get("_label") in {
            item["label"] for item in LABELLED_CLAIMS
        }:
            claim["_hand_labelled"] = True
    splits = _split(claims)

    repo_cache: dict[str, tuple[Path, list[Any]]] = {}
    for repo in REPOSITORIES.values():
        repository_path, indexed_files = _repo_inputs(repo["id"])
        repo_cache[repo["id"]] = (repository_path, indexed_files)

    all_results: list[dict[str, Any]] = []
    for claim in claims:
        repo_key = claim.get("_repo") or BEHAVIOURAL_REPO
        if repo_key == BEHAVIOURAL_REPO:
            repo_key = "fastapi"
        repository_id = REPOSITORIES[repo_key]["id"]
        repository_path, indexed_files = repo_cache[repository_id]
        all_results.append(_evaluate(claim, repository_id, repository_path, indexed_files))

    overall = _metrics(all_results)
    claim_split = {
        claim["_id"]: split
        for split, split_claims in splits.items()
        for claim in split_claims
    }
    by_split = {
        split: _metrics([result for result in all_results if claim_split.get(result.get("claim_id")) == split])
        for split in ("dev", "held_out")
    }
    report = {
        "label": "HALLUCINATION_VERIFIER_EXPANDED",
        "n_examples": len(all_results),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": {"provider": "deterministic", "model": None},
        "note": (
            "Labels come from the frozen indexed snapshot/source for static claims and are "
            "manual for behavioural claims. The 20 hand-labelled examples are in dev; "
            "generated claims are split deterministically. No threshold or blocking behavior "
            "is tuned on either split."
        ),
        "overall": overall,
        "by_split": by_split,
        "failures": overall["failures"],
        "label_distribution": overall["label_distribution"],
        "blocking_distribution": overall["blocking_distribution"],
    }
    out = Path(__file__).resolve().parent / "results" / "hallucination_verifier.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(f"Examples: {report['n_examples']}")
    print(f"Overall macro P/R/F1: {overall['macro']}")
    print(f"Failures: {len(overall['failures'])}")
    for split_name, metrics in by_split.items():
        print(f"{split_name}: n={metrics['n_examples']} macro F1={metrics['macro']['f1']}")
    print(f"Saved: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())