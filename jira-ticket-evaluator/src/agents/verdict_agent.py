from __future__ import annotations

try:
    from src.models.schemas import EvaluationResult, RequirementEvaluation, RequirementStatus
except ImportError:
    from models.schemas import EvaluationResult, RequirementEvaluation, RequirementStatus


class VerdictGeneratorAgent:
    def generate(self, evaluations: list[RequirementEvaluation]) -> EvaluationResult:
        if not evaluations:
            return EvaluationResult(
                verdict=RequirementStatus.FAIL,
                confidence=0.0,
                requirements=[],
                notes="No requirement evaluations were generated.",
            )

        pass_count = sum(1 for item in evaluations if item.status == RequirementStatus.PASS)
        partial_count = sum(1 for item in evaluations if item.status == RequirementStatus.PARTIAL)
        fail_count = sum(1 for item in evaluations if item.status == RequirementStatus.FAIL)
        total = len(evaluations)

        if fail_count == 0 and partial_count == 0:
            verdict = RequirementStatus.PASS
        elif pass_count == 0 and partial_count == 0:
            verdict = RequirementStatus.FAIL
        else:
            verdict = RequirementStatus.PARTIAL

        confidence = sum(item.confidence for item in evaluations) / total
        notes = (
            f"PASS: {pass_count}, PARTIAL: {partial_count}, FAIL: {fail_count}, "
            f"Total requirements: {total}"
        )

        return EvaluationResult(
            verdict=verdict,
            confidence=round(confidence, 3),
            requirements=evaluations,
            notes=notes,
        )
