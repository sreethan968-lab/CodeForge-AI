"""Evidence assessment and abstention calibration for adaptive RAG."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from app.services.claim_verification import (
    ClaimVerificationReport,
    extract_claims,
    verify_claims,
)
from app.services.search_indexer import tokenize

ConcreteClaimTypes = {"file_path", "symbol", "method", "import"}


@dataclass
class EntityCheck:
    claim: dict[str, object]
    classification: str
    blocking: bool
    reason: str
    path: str | None
    name: str | None


@dataclass
class EvidenceAssessment:
    status: str
    quality: float
    quality_reasons: list[str] = field(default_factory=list)
    question_claims: list[dict[str, object]] = field(default_factory=list)
    entity_checks: list[EntityCheck] = field(default_factory=list)
    missing_entities: list[dict[str, object]] = field(default_factory=list)
    incomplete_entities: list[dict[str, object]] = field(default_factory=list)
    supported_entities: list[dict[str, object]] = field(default_factory=list)
    blocking_claims: list[dict[str, object]] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "quality": self.quality,
            "quality_reasons": self.quality_reasons,
            "missing_entities": self.missing_entities,
            "incomplete_entities": self.incomplete_entities,
            "supported_entities": self.supported_entities,
            "blocking_claims": self.blocking_claims,
            "recommendations": self.recommendations,
        }


def _claim_path(claim: dict[str, object]) -> str | None:
    path = claim.get("path")
    return str(path) if path else None


def _claim_name(claim: dict[str, object]) -> str | None:
    name = claim.get("name") or claim.get("module")
    return str(name) if name else None


def _result_path(result) -> str | None:
    for reference in result.evidence:
        if reference.path:
            return reference.path
    return _claim_path({
        "path": result.claim_text if result.claim_type == "file_path" else None,
    })


def _result_name(result) -> str | None:
    if result.claim_type in {"symbol", "method"}:
        return str(result.claim_text).split()[-1] if result.claim_text else None
    if result.claim_type == "import":
        return str(result.claim_text).split()[-1] if result.claim_text else None
    return None


def _quality(
    question: str,
    citations: list,
    checks: list[EntityCheck],
) -> tuple[float, list[str]]:
    query_terms = set(tokenize(question))
    citation_paths = {getattr(item, "path", None) for item in citations}
    citation_paths.discard(None)
    entity_paths = {check.path for check in checks if check.path}
    path_coverage = (
        len(entity_paths & citation_paths) / len(entity_paths)
        if entity_paths
        else None
    )
    if query_terms:
        hits = sum(
            1
            for term in query_terms
            if any(term in tokenize(getattr(item, "snippet", "") or "") for item in citations)
        )
        term_coverage = hits / len(query_terms)
    else:
        term_coverage = 0.0
    diversity = len(citation_paths) / min(5, max(1, len(citations)))
    if path_coverage is None:
        quality = 0.5 * term_coverage + 0.5 * diversity
        reasons = ["no concrete question entity paths; quality uses term overlap and source diversity"]
    else:
        quality = 0.5 * path_coverage + 0.3 * term_coverage + 0.2 * diversity
        reasons = [
            f"question entity path coverage={path_coverage:.2f}",
            f"query term coverage={term_coverage:.2f}",
            f"citation diversity={diversity:.2f}",
        ]
    quality = round(max(0.0, min(1.0, quality)), 4)
    return quality, reasons


def _check(claim: dict[str, object], result) -> EntityCheck:
    return EntityCheck(
        claim=claim,
        classification=result.classification,
        blocking=bool(result.blocking),
        reason=str(result.reason),
        path=_claim_path(claim),
        name=_claim_name(claim),
    )


def _status(
    citations: list,
    checks: list[EntityCheck],
    quality: float,
    threshold: float,
) -> str:
    if not citations:
        return "no_evidence"
    if any(check.classification == "contradicted" and check.blocking for check in checks):
        return "missing_entity"
    if any(
        check.classification == "insufficient_evidence" and check.blocking
        for check in checks
    ):
        return "incomplete_indexing"
    if any(check.blocking and check.classification in {"contradicted", "insufficient_evidence"} for check in checks):
        return "insufficient_evidence"
    if quality >= threshold:
        return "sufficient"
    return "insufficient_evidence"


def _recommendations(status: str, checks: list[EntityCheck], quality: float) -> list[str]:
    if status == "no_evidence":
        return ["Retrieve evidence or abstain with a no-evidence message."]
    if status == "missing_entity":
        return [
            "The question presumes a symbol/file/path that is absent from a parsed index; "
            "abstain with verified absence or answer a non-existence question explicitly."
        ]
    if status == "incomplete_indexing":
        return [
            "Absence cannot be verified because the relevant file analysis/index is incomplete; "
            "refine with graph/lexical retrieval or report incomplete indexing."
        ]
    if status == "insufficient_evidence" and quality < 0.35:
        return [
            "Retrieval quality is low; reformulate, target exact symbols/imports, "
            "add graph context, rerank, and retry."
        ]
    return ["Early stop: evidence is sufficient under the calibrated thresholds."]


def assess_question_evidence(
    repository_id: str,
    repository_path,
    indexed_files: list,
    question: str,
    citations: list,
    quality_threshold: float = 0.35,
) -> EvidenceAssessment:
    context_paths = [getattr(item, "path", None) for item in citations]
    context_paths = [path for path in context_paths if path]
    claims = [
        claim
        for claim in extract_claims(
            question, context_paths, presumed_present=True
        )
        if claim.get("type") in ConcreteClaimTypes
    ]
    checks: list[EntityCheck] = []
    if claims:
        report = verify_claims(
            repository_id=repository_id,
            repository_path=repository_path,
            indexed_files=indexed_files,
            claims=claims,
        )
        checks = [_check(claim, result) for claim, result in zip(claims, report.results)]

    missing = [
        {"claim": check.claim, "reason": check.reason, "path": check.path, "name": check.name}
        for check in checks
        if check.classification == "contradicted" and check.blocking
    ]
    incomplete = [
        {"claim": check.claim, "reason": check.reason, "path": check.path, "name": check.name}
        for check in checks
        if check.classification == "insufficient_evidence" and check.blocking
    ]
    supported = [
        {"claim": check.claim, "path": check.path, "name": check.name}
        for check in checks
        if check.classification == "supported"
    ]
    quality, reasons = _quality(question, citations, checks)
    status = _status(citations, checks, quality, quality_threshold)
    return EvidenceAssessment(
        status=status,
        quality=quality,
        quality_reasons=reasons,
        question_claims=claims,
        entity_checks=checks,
        missing_entities=missing,
        incomplete_entities=incomplete,
        supported_entities=supported,
        recommendations=_recommendations(status, checks, quality),
    )


def assess_answer_verification(
    question: str,
    citations: list,
    report: ClaimVerificationReport,
    quality_threshold: float = 0.35,
) -> EvidenceAssessment:
    checks: list[EntityCheck] = []
    for result in report.results:
        if result.claim_type not in {
            "file_path",
            "symbol",
            "method",
            "import",
            "line_range",
            "snippet",
        }:
            continue
        path = result.claim_path or _result_path(result)
        name = result.claim_name or _result_name(result)
        checks.append(
            EntityCheck(
                claim={
                    "type": result.claim_type,
                    "text": result.claim_text,
                    "path": path,
                    "name": name,
                },
                classification=result.classification,
                blocking=bool(result.blocking),
                reason=str(result.reason),
                path=path,
                name=name,
            )
        )

    missing = [
        {
            "claim": check.claim,
            "reason": check.reason,
            "path": check.path,
            "name": check.name,
        }
        for check in checks
        if check.classification == "contradicted" and check.blocking
    ]
    incomplete = [
        {
            "claim": check.claim,
            "reason": check.reason,
            "path": check.path,
            "name": check.name,
        }
        for check in checks
        if check.classification == "insufficient_evidence" and check.blocking
    ]
    supported = [
        {"claim": check.claim, "path": check.path, "name": check.name}
        for check in checks
        if check.classification == "supported"
    ]
    blocking_claims = [
        result.to_dict()
        for result in report.blocking_unsupported_claims
    ]
    quality, reasons = _quality(question, citations, checks)
    if missing:
        status = "missing_entity"
    elif incomplete:
        status = "incomplete_indexing"
    elif blocking_claims:
        status = "insufficient_evidence"
    elif quality >= quality_threshold:
        status = "sufficient"
    else:
        status = "insufficient_evidence"
    return EvidenceAssessment(
        status=status,
        quality=quality,
        quality_reasons=reasons,
        entity_checks=checks,
        missing_entities=missing,
        incomplete_entities=incomplete,
        supported_entities=supported,
        blocking_claims=blocking_claims,
        recommendations=_recommendations(status, checks, quality),
    )


def combine_assessments(
    question_assessment: EvidenceAssessment,
    answer_assessment: EvidenceAssessment,
) -> EvidenceAssessment:
    missing = question_assessment.missing_entities + answer_assessment.missing_entities
    incomplete = question_assessment.incomplete_entities + answer_assessment.incomplete_entities
    supported = question_assessment.supported_entities + answer_assessment.supported_entities
    blocking = question_assessment.blocking_claims + answer_assessment.blocking_claims
    checks = question_assessment.entity_checks + answer_assessment.entity_checks
    quality_reasons = question_assessment.quality_reasons + answer_assessment.quality_reasons
    if missing:
        status = "missing_entity"
    elif incomplete:
        status = "incomplete_indexing"
    elif blocking:
        status = "insufficient_evidence"
    elif question_assessment.quality >= 0.35 or answer_assessment.quality >= 0.35:
        status = "sufficient"
    else:
        status = "insufficient_evidence"
    quality = max(question_assessment.quality, answer_assessment.quality)
    return EvidenceAssessment(
        status=status,
        quality=quality,
        quality_reasons=quality_reasons,
        entity_checks=checks,
        missing_entities=missing,
        incomplete_entities=incomplete,
        supported_entities=supported,
        blocking_claims=blocking,
        recommendations=_recommendations(status, checks, quality),
    )