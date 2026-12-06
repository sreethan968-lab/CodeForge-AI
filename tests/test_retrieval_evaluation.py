"""Evaluation metrics for repository retrieval."""

from evaluation.run_retrieval import score_paths


def test_score_paths_uses_expected_set_and_first_relevant_rank() -> None:
    recall, reciprocal_rank = score_paths(
        ["src/other.py", "src/expected.py", "src/expected.py"],
        {"src/expected.py", "src/missing.py"},
    )

    assert recall == 0.5
    assert reciprocal_rank == 0.5


def test_score_paths_without_expected_paths_is_zero() -> None:
    assert score_paths(["src/expected.py"], set()) == (0.0, 0.0)
