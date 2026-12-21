from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.phase63 import router


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "\n".join(json.dumps(row) for row in rows) + "\n",
        encoding="utf-8",
    )


def _saved_row(suite: str, question_id: str, architecture: str, answer: str) -> dict:
    return {
        "_suite": suite,
        "question_id": question_id,
        "architecture": architecture,
        "repo": "fastapi",
        "split": "development",
        "abstained": False,
        "abstain_expected": False,
        "abstention_correct": True,
        "answer": answer,
        "citations": [],
        "claims_total": 2,
        "claims_supported": 1,
        "claims_unsupported": 1,
        "wall_ms": 1000,
        "retrieval_ms": 100,
        "generation_ms": 900,
        "retry_count": 0,
        "error": None,
    }


def _fresh_row(suite: str, question_id: str, architecture: str, status: str = "verified") -> dict:
    return {
        "suite": suite,
        "question_id": question_id,
        "architecture": architecture,
        "verification_status": status,
        "claims_total": 2,
        "supported": 1,
        "contradicted": 0,
        "insufficient_evidence": 1,
        "factual_errors": 0,
        "unsupported_aggregate": 1,
        "unsupported_not_contradicted": 1,
    }


def _client(tmp_path: Path):
    results = tmp_path / "results"
    results.mkdir(exist_ok=True)
    _write_jsonl(
        results / "saved_answer_claim_verification.jsonl",
        [
            _fresh_row("benchmark", "q1", "adaptive_hybrid_verified"),
            _fresh_row("ablations", "q2", "full_adaptive_verified", "no_claims_extracted"),
        ],
    )
    phase62 = tmp_path / "phase62"
    phase62.mkdir(exist_ok=True)
    _write_jsonl(
        phase62 / "benchmark.jsonl",
        [_saved_row("benchmark", "q1", "adaptive_hybrid_verified", 'line1\nline2, "quoted"'),],
    )
    _write_jsonl(
        phase62 / "ablations.jsonl",
        [_saved_row("ablations", "q2", "full_adaptive_verified", "another answer")],
    )
    review_db = tmp_path / "reviews.db"
    import app.api.phase63 as phase63

    phase63.RESULTS_DIR = results
    phase63.PHASE62_DIR = phase62
    phase63.REVIEW_DB = review_db
    app = FastAPI()
    app.include_router(router)
    return TestClient(app), phase63


def test_review_queue_pending_and_csv_do_not_invent_rubric(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    queue = client.get("/evaluation/phase63/review/queue")
    assert queue.status_code == 200
    payload = queue.json()
    assert payload["total"] == 2
    assert {row["review_status"] for row in payload["rows"]} == {"pending_human_review"}
    assert all(row["answer_correctness_rubric"] is None for row in payload["rows"])

    csv_response = client.get("/evaluation/phase63/review/export.csv")
    assert csv_response.status_code == 200
    assert csv_response.headers["content-type"].startswith("text/csv")
    body = csv_response.text
    assert "answer_correctness_rubric" in body
    assert "pending_human_review" in body
    parsed = list(csv.DictReader(io.StringIO(body)))
    assert len(parsed) == 2
    assert all(row["answer_correctness_rubric"] == "" for row in parsed)
    assert parsed[0]["answer"] == 'line1\nline2, "quoted"'
    assert parsed[0]["fresh_claims_total"] == "2"
    assert parsed[0]["fresh_insufficient_evidence"] == "1"


def test_human_decision_updates_queue_and_summary(tmp_path: Path) -> None:
    client, phase63 = _client(tmp_path)
    response = client.post(
        "/evaluation/phase63/review/decisions",
        json={
            "decisions": [
                {
                    "suite": "benchmark",
                    "question_id": "q1",
                    "architecture": "adaptive_hybrid_verified",
                    "rubric": "partially_correct",
                    "reviewer": "human-reviewer",
                    "notes": "Core answer correct, missing a detail.",
                }
            ]
        },
    )
    assert response.status_code == 200
    assert response.json()["saved"] == 1
    assert response.json()["human_evaluation"]["reviewed"] == 1
    assert response.json()["human_evaluation"]["pending_human_review"] == 1
    assert response.json()["human_evaluation"]["rubric_counts"]["partially_correct"] == 1

    queue = client.get("/evaluation/phase63/review/queue").json()
    reviewed = next(row for row in queue["rows"] if row["question_id"] == "q1")
    assert reviewed["review_status"] == "reviewed"
    assert reviewed["answer_correctness_rubric"] == "partially_correct"
    assert reviewed["reviewer"] == "human-reviewer"

    csv_response = client.get("/evaluation/phase63/review/export.csv")
    assert "partially_correct" in csv_response.text
    assert "human-reviewer" in csv_response.text


def test_invalid_rubric_and_missing_reviewer_are_rejected(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    invalid_rubric = client.post(
        "/evaluation/phase63/review/decisions",
        json={
            "decisions": [
                {
                    "suite": "benchmark",
                    "question_id": "q1",
                    "architecture": "adaptive_hybrid_verified",
                    "rubric": "proxy_score_90",
                    "reviewer": "human-reviewer",
                }
            ]
        },
    )
    assert invalid_rubric.status_code == 422

    missing_reviewer = client.post(
        "/evaluation/phase63/review/decisions",
        json={
            "decisions": [
                {
                    "suite": "benchmark",
                    "question_id": "q1",
                    "architecture": "adaptive_hybrid_verified",
                    "rubric": "correct",
                }
            ]
        },
    )
    assert missing_reviewer.status_code == 422


def test_unknown_or_duplicate_review_keys_are_rejected(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)

    unknown = client.post(
        "/evaluation/phase63/review/decisions",
        json={
            "decisions": [
                {
                    "suite": "benchmark",
                    "question_id": "missing",
                    "architecture": "adaptive_hybrid_verified",
                    "rubric": "correct",
                    "reviewer": "human-reviewer",
                }
            ]
        },
    )
    assert unknown.status_code == 422
    assert unknown.json()["detail"]["unknown_keys"]

    duplicate = client.post(
        "/evaluation/phase63/review/decisions",
        json={
            "decisions": [
                {
                    "suite": "benchmark",
                    "question_id": "q1",
                    "architecture": "adaptive_hybrid_verified",
                    "rubric": "correct",
                    "reviewer": "first-reviewer",
                },
                {
                    "suite": "benchmark",
                    "question_id": "q1",
                    "architecture": "adaptive_hybrid_verified",
                    "rubric": "incorrect",
                    "reviewer": "second-reviewer",
                },
            ]
        },
    )
    assert duplicate.status_code == 422
    assert duplicate.json()["detail"]["duplicate_keys"]


def test_decisions_persist_across_api_clients(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    payload = {
        "decisions": [
            {
                "suite": "benchmark",
                "question_id": "q1",
                "architecture": "adaptive_hybrid_verified",
                "rubric": "correct",
                "reviewer": "persistent-reviewer",
                "notes": "Saved in the separate review database.",
            }
        ]
    }
    assert client.post(
        "/evaluation/phase63/review/decisions", json=payload
    ).status_code == 200

    reloaded_client, _ = _client(tmp_path)
    queue = reloaded_client.get("/evaluation/phase63/review/queue").json()
    reviewed = next(row for row in queue["rows"] if row["question_id"] == "q1")
    assert reviewed["review_status"] == "reviewed"
    assert reviewed["answer_correctness_rubric"] == "correct"
    assert reviewed["reviewer"] == "persistent-reviewer"


def test_review_upsert_replaces_prior_human_decision(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    first = {
        "suite": "benchmark",
        "question_id": "q1",
        "architecture": "adaptive_hybrid_verified",
        "rubric": "correct",
        "reviewer": "first-reviewer",
    }
    second = {
        "suite": "benchmark",
        "question_id": "q1",
        "architecture": "adaptive_hybrid_verified",
        "rubric": "partially_correct",
        "reviewer": "second-reviewer",
        "notes": "Revised after re-reading the answer.",
    }
    assert client.post(
        "/evaluation/phase63/review/decisions", json={"decisions": [first]}
    ).status_code == 200
    assert client.post(
        "/evaluation/phase63/review/decisions", json={"decisions": [second]}
    ).status_code == 200

    queue = client.get("/evaluation/phase63/review/queue").json()
    reviewed = next(row for row in queue["rows"] if row["question_id"] == "q1")
    assert reviewed["answer_correctness_rubric"] == "partially_correct"
    assert reviewed["reviewer"] == "second-reviewer"
    assert reviewed["notes"] == second["notes"]

    csv_text = client.get("/evaluation/phase63/review/export.csv").text
    assert "partially_correct" in csv_text
    assert "second-reviewer" in csv_text
    assert "first-reviewer" not in csv_text