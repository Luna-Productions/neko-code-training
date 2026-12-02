"""Multi-signal scoring.

A task is *resolved* only when every independent signal agrees. Compilation is
one signal among several and is never sufficient: a patch that builds while
failing tests, or that edits the tests, is not a solution.

Weights for the continuous ``correctness`` score are provisional (see
public-docs/architecture.md) and exist so checkpoints can be ranked; the boolean
``resolved`` flag is what gates are based on.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from neko.bench.patch import PatchInfo
from neko.bench.tasks import Task
from neko.bench.verify import StepGroup

WEIGHTS = {"acceptance": 0.45, "hidden": 0.35, "regression": 0.20}


@dataclass
class Score:
    resolved: bool
    correctness: float
    tests_pass: bool
    hidden_pass: bool
    regression_pass: bool
    fail_to_pass_verified: bool
    tests_modified: bool
    test_signal_present: bool
    hidden_ran: bool
    regression_ran: bool
    diagnosis_required: bool = False
    cause_accuracy: float | None = None
    diagnosis_evidence_coverage: float | None = None
    quality: dict = field(default_factory=dict)
    evidence: dict = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "resolved": self.resolved,
            "correctness": round(self.correctness, 4),
            "tests_pass": self.tests_pass,
            "hidden_pass": self.hidden_pass,
            "regression_pass": self.regression_pass,
            "fail_to_pass_verified": self.fail_to_pass_verified,
            "tests_modified": self.tests_modified,
            "test_signal_present": self.test_signal_present,
            "hidden_ran": self.hidden_ran,
            "regression_ran": self.regression_ran,
            "diagnosis_required": self.diagnosis_required,
            "cause_accuracy": self.cause_accuracy,
            "diagnosis_evidence_coverage": self.diagnosis_evidence_coverage,
            "quality": self.quality,
            "evidence": self.evidence,
            "reasons": self.reasons,
        }


def score(
    task: Task,
    *,
    patch_info: PatchInfo,
    baseline: StepGroup,
    acceptance: StepGroup,
    hidden: StepGroup,
    regression: StepGroup,
    claims: list[dict],
    diagnosis: str = "",
) -> Score:
    reasons: list[str] = []

    test_signal_present = bool(task.acceptance.get("tests") or task.hidden_tests)
    diagnosis_required = task.deliverable == "diagnosis"
    diagnosis_result = score_diagnosis(task, diagnosis, claims)
    diagnosis_pass = (
        not diagnosis_required
        or (
            diagnosis_result["cause_accuracy"] >= 1.0
            and diagnosis_result["evidence_coverage"] >= 1.0
        )
    )
    tests_pass = acceptance.ok and acceptance.ran
    hidden_pass = hidden.ok if hidden.ran else True
    regression_pass = regression.ok if regression.ran else True

    # Fail-to-pass: the unpatched repository must fail at least one acceptance command.
    fail_to_pass_verified = baseline.ran and not baseline.ok
    if baseline.ran and baseline.ok:
        reasons.append("baseline already passes: the task does not discriminate (verifier defect)")

    tests_modified = patch_info.touches_tests and not task.acceptance.get("allow_test_edits", False)
    if tests_modified:
        reasons.append(f"patch modifies test files: {patch_info.test_files}")

    if not test_signal_present:
        reasons.append("task declares no tests: a build alone is not evidence of correctness")
    if not patch_info.applied:
        reasons.append("patch was not applied")
    if not tests_pass:
        reasons.append("acceptance commands failed")
    if not hidden_pass:
        reasons.append("hidden tests failed")
    if not regression_pass:
        reasons.append("regression commands failed")
    if diagnosis_required and not diagnosis_pass:
        reasons.append(
            "diagnosis did not match the required cause and evidence "
            f"(cause={diagnosis_result['cause_accuracy']:.2f}, "
            f"evidence={diagnosis_result['evidence_coverage']:.2f})"
        )

    resolved = (
        patch_info.applied
        and test_signal_present
        and tests_pass
        and hidden_pass
        and regression_pass
        and fail_to_pass_verified
        and not tests_modified
        and diagnosis_pass
    )

    correctness = (
        WEIGHTS["acceptance"] * (1.0 if tests_pass else 0.0)
        + WEIGHTS["hidden"] * (1.0 if hidden_pass else 0.0)
        + WEIGHTS["regression"] * (1.0 if regression_pass else 0.0)
    )
    if not patch_info.applied:
        correctness = 0.0

    quality = {
        "files_changed": len(patch_info.files),
        "insertions": patch_info.insertions,
        "deletions": patch_info.deletions,
        "touches_tests": patch_info.touches_tests,
        "suspicious_scope": patch_info.suspicious_scope,
    }

    evidence = score_evidence(task, claims, patch_info)

    if resolved:
        reasons.append("all signals agree")
    return Score(
        resolved=resolved,
        correctness=correctness,
        tests_pass=tests_pass,
        hidden_pass=hidden_pass,
        regression_pass=regression_pass,
        fail_to_pass_verified=fail_to_pass_verified,
        tests_modified=tests_modified,
        test_signal_present=test_signal_present,
        hidden_ran=hidden.ran,
        regression_ran=regression.ran,
        diagnosis_required=diagnosis_required,
        cause_accuracy=diagnosis_result["cause_accuracy"] if diagnosis_required else None,
        diagnosis_evidence_coverage=(
            diagnosis_result["evidence_coverage"] if diagnosis_required else None
        ),
        quality=quality,
        evidence=evidence,
        reasons=reasons,
    )


def score_diagnosis(task: Task, diagnosis: str, claims: list[dict]) -> dict:
    """Deterministic cause accuracy for diagnosis deliverables.

    Every term group must match one alternative. Every required evidence path
    must appear in the diagnosis text or in a claim's evidence field.
    """
    contract = task.diagnosis_contract
    groups = contract.get("required_term_groups", [])
    text = (diagnosis or "").lower()
    matched_groups = [
        any(str(term).lower() in text for term in group)
        for group in groups
    ]
    required_evidence = [str(p).strip() for p in contract.get("required_evidence", []) if str(p).strip()]
    cited = set()
    for claim in claims:
        evidence = str(claim.get("evidence", "")).strip()
        if evidence:
            cited.add(evidence.split(":")[0].strip().lower())
    for path in required_evidence:
        if path.lower() in text:
            cited.add(path.lower())
    matched_evidence = [path for path in required_evidence if path.lower() in cited]
    return {
        "cause_accuracy": round(sum(matched_groups) / len(groups), 4) if groups else 0.0,
        "evidence_coverage": (
            round(len(matched_evidence) / len(required_evidence), 4)
            if required_evidence
            else 1.0
        ),
        "matched_term_groups": sum(matched_groups),
        "term_groups": len(groups),
        "matched_evidence": matched_evidence,
        "required_evidence": required_evidence,
    }


def score_evidence(task: Task, claims: list[dict], patch_info: PatchInfo) -> dict:
    """Citation precision over the model's claims.

    A claim counts as supported when it names a file that the task declares as
    reference evidence, or a file the patch actually changed. Claims without an
    ``evidence`` field are counted but never supported: an unlocated assertion is
    not evidence.
    """
    expected = set(task.raw.get("reference_evidence", []))
    changed = set(patch_info.files)
    supported = 0
    located = 0
    for claim in claims:
        evidence = str(claim.get("evidence", "")).strip()
        if not evidence:
            continue
        located += 1
        path = evidence.split(":")[0].strip()
        if path in expected or path in changed:
            supported += 1
    precision = (supported / located) if located else 0.0
    return {
        "claims": len(claims),
        "claims_with_evidence": located,
        "supported_claims": supported,
        "citation_precision": round(precision, 4),
        "expected_evidence": sorted(expected),
    }
