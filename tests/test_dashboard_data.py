"""Tests for dashboard metrics, abstention/confusion logic, and suite loading."""

import json
from pathlib import Path

from evaluation import dashboard_data


def _row(
    question_id: str,
    config: str,
    *,
    abstained: bool,
    expected: bool,
    recall: float = 0.5,
    citations: int = 2,
    claims_total: int = 0,
    supported: int = 0,
    unsupported: int = 0,
    blocking: bool = False,
    retry: int = 0,
    wall_ms: float = 1000.0,
    suite: str = "benchmark",
    split: str = "development",
) -> dict:
    return {
        "question_id": question_id,
        "config": config,
        "suite": suite,
        "split": split,
        "repo": "fastapi",
        "category": "code_understanding",
        "abstained": abstained,
        "abstain_expected": expected,
        "abstention_correct": abstained == expected,
        "citation_precision": 1.0 if citations else 0.0,
        "reference_recall": recall,
        "recall_at_k": recall,
        "mrr": recall,
        "citations": [{"path": "fastapi/app.py", "start_line": 1, "end_line": 2}] * citations,
        "claims_total": claims_total,
        "claims_supported": supported,
        "claims_unsupported": unsupported,
        "has_blocking_unsupported_claims": blocking,
        "retry_count": retry,
        "wall_ms": wall_ms,
        "retrieval_ms": 100.0,
        "generation_ms": wall_ms - 100.0,
        "question": f"Question {question_id}",
        "expected_answer": "Expected",
        "abstain_expected_flag": expected,
        "answer": "" if abstained else "Answer",
    }


def test_abstention_confusion_matrix():
    rows = [
        _row("q1", "adaptive", abstained=True, expected=True),
        _row("q2", "adaptive", abstained=False, expected=True),
        _row("q3", "adaptive", abstained=True, expected=False),
        _row("q4", "adaptive", abstained=False, expected=False),
    ]
    matrix = dashboard_data._abstention_confusion(rows)
    assert matrix["matrix"] == {
        "predicted_abstain": {"actual_abstain": 1, "actual_answer": 1},
        "predicted_answer": {"actual_abstain": 1, "actual_answer": 1},
    }
    assert matrix["precision"] == 0.5
    assert matrix["recall"] == 0.5
    assert matrix["f1"] == 0.5
    assert matrix["accuracy"] == 0.5


def test_aggregate_claims_abstentions_and_counts():
    rows = [
        _row(
            "q1",
            "adaptive",
            abstained=True,
            expected=True,
            claims_total=4,
            supported=3,
            unsupported=1,
            retry=1,
        ),
        _row("q2", "adaptive", abstained=False, expected=False, claims_total=0),
    ]
    aggregate = dashboard_data._aggregate(rows)
    assert aggregate["n"] == 2
    assert aggregate["claims_total"] == 4
    assert aggregate["claims_supported"] == 3
    assert aggregate["claims_unsupported"] == 1
    assert aggregate["unsupported_claim_rate"]["estimate"] == 0.25
    assert aggregate["counts"]["correct_abstentions"] == 1
    assert aggregate["counts"]["correct_answers"] == 1
    assert aggregate["retry_rows"] == 1
    assert aggregate["retry_count_mean"]["estimate"] == 0.5


def test_failure_reasons_and_summary():
    rows = [
        _row("q1", "adaptive", abstained=True, expected=False),
        _row("q2", "adaptive", abstained=False, expected=True),
        _row(
            "q3",
            "adaptive",
            abstained=False,
            expected=False,
            claims_total=5,
            unsupported=2,
            blocking=True,
        ),
        _row("q4", "adaptive", abstained=False, expected=False),
    ]
    rows[3]["error"] = "model timeout"
    summary = dashboard_data._failure_summary(rows)
    assert summary["false_abstentions"] == 1
    assert summary["abstention_misses"] == 1
    assert summary["unsupported_claim_rows"] == 1
    assert summary["blocking_claim_rows"] == 1
    assert summary["error_rows"] == 1
    assert summary["total_failure_rows"] == 4


def test_before_after_paired_delta_by_config():
    before = [
        _row("q1", "x", abstained=False, expected=False, recall=0.25),
        _row("q2", "x", abstained=False, expected=False, recall=0.75),
    ]
    after = [
        _row("q1", "x", abstained=False, expected=False, recall=0.75),
        _row("q2", "x", abstained=False, expected=False, recall=0.75),
    ]
    result = dashboard_data._before_after(before, after)
    comparison = next(
        item
        for item in result["by_config"]["x"]["comparisons"]
        if item["metric"] == "reference_recall"
    )
    assert comparison["n_pairs"] == 2
    assert comparison["before"] == 0.5
    assert comparison["after"] == 0.75
    assert comparison["delta"] == 0.25
    assert comparison["ci_low"] <= comparison["delta"] <= comparison["ci_high"]


def test_suite_rows_normalizes_new_ablation_rows(tmp_path: Path):
    benchmark = {
        "question_id": "q1",
        "architecture": "adaptive_hybrid_verified",
        "experiment_version": "v1",
        "abstained": False,
        "answer": "Answer",
    }
    ablation = {
        "question_id": "q1",
        "architecture": "llm_only",
        "experiment_version": "v1",
        "abstained": False,
        "answer": "Answer",
    }
    (tmp_path / "benchmark.jsonl").write_text(
        json.dumps(benchmark) + "\n", encoding="utf-8"
    )
    (tmp_path / "ablations.jsonl").write_text(
        json.dumps(ablation) + "\n", encoding="utf-8"
    )
    benchmark_rows, ablation_rows = dashboard_data._suite_rows(tmp_path, "v1")
    assert len(benchmark_rows) == 1
    assert benchmark_rows[0]["config"] == "adaptive_hybrid_verified"
    assert len(ablation_rows) == 1
    assert ablation_rows[0]["config"] == "llm_only"
    assert ablation_rows[0]["suite"] == "ablations"


def test_question_summaries_use_splits_and_corrections():
    rows = [
        _row("q1", "adaptive", abstained=False, expected=False),
        _row("q2", "adaptive", abstained=True, expected=True),
    ]
    rows[1]["correction_id"] = "cu-002-snapshot-2026-12-19"
    rows[1]["question_original"] = "Original question"
    rows[1].pop("split")
    splits = {"development": ["q1"], "held_out": ["q2"]}
    summaries = dashboard_data._question_summaries(rows, splits)
    assert summaries[0]["split"] == "development"
    assert summaries[1]["split"] == "held_out"
    assert summaries[1]["correction_id"] == "cu-002-snapshot-2026-12-19"
    assert summaries[1]["question_original"] == "Original question"


def test_phase62_payload_by_suite_config_uses_nested_suite_config_contract():
    payload = dashboard_data._build_dashboard_payload_uncached("phase6.2")
    by_suite_config = payload["summary"]["by_suite_config"]
    assert set(by_suite_config) == {"benchmark", "ablations"}
    assert set(by_suite_config["benchmark"]) == {
        "llm_only",
        "semantic_rag",
        "hybrid_rag",
        "adaptive_hybrid_verified",
    }
    assert set(by_suite_config["ablations"]) == {
        "llm_only",
        "semantic_only",
        "lexical_only",
        "hybrid_no_verify",
        "full_adaptive_verified",
    }
    assert by_suite_config["benchmark"]["adaptive_hybrid_verified"]["n"] == 100
    assert by_suite_config["ablations"]["full_adaptive_verified"]["n"] == 100
    # Flat suite:config keys remain confined to the separate abstention map.
    assert "benchmark:adaptive_hybrid_verified" in payload["summary"]["abstention_by_suite_config"]
    assert all(
        isinstance(configs, dict)
        for configs in by_suite_config.values()
    )


def test_aggregate_single_row_has_no_ci():
    aggregate = dashboard_data._aggregate(
        [_row("q1", "adaptive", abstained=True, expected=True)]
    )
    assert aggregate["abstention_accuracy"]["estimate"] == 1.0
    assert aggregate["abstention_accuracy"]["ci_low"] is None
    assert aggregate["abstention_accuracy"]["method"] == "none (n<2)"