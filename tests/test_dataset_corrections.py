"""Dataset correction tests: original data preserved, corrections opt-in."""

from evaluation.dataset import get_dataset_metadata, load_questions


def test_correction_applies_only_when_requested():
    original = {question["id"]: question for question in load_questions()}
    corrected = {question["id"]: question for question in load_questions(apply_corrections=True)}

    assert original["cu-002"]["question"] == (
        "What does the get_path_params function in fastapi/routing.py do?"
    )
    assert corrected["cu-002"]["question"] == (
        "What does the get_request_handler function in fastapi/routing.py do?"
    )
    assert corrected["cu-002"]["original"]["question"] == original["cu-002"]["question"]
    assert corrected["cu-002"]["correction_id"] == "cu-002-snapshot-2026-12-19"
    assert len(load_questions()) == 100
    assert len(load_questions(apply_corrections=True)) == 100


def test_correction_metadata():
    metadata = get_dataset_metadata()
    assert metadata["correction_version"] == "1.0.0"
    assert metadata["correction_count"] == 1
    assert metadata["corrections"][0]["question_id"] == "cu-002"
    assert metadata["corrections"][0]["snapshot"]["existing_symbol"] == "get_request_handler"