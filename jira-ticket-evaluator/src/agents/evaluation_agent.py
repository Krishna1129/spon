from __future__ import annotations

import re

try:
    from src.agents.llm_utils import LLMClient
    from src.models.schemas import PRData, Requirement, RequirementEvaluation, RequirementStatus
except ImportError:
    from agents.llm_utils import LLMClient
    from models.schemas import PRData, Requirement, RequirementEvaluation, RequirementStatus


class RequirementEvaluationAgent:
    def __init__(self) -> None:
        self.llm = LLMClient()

    def evaluate(
        self,
        requirements: list[Requirement],
        pr_data: PRData,
        code_summary: str,
    ) -> list[RequirementEvaluation]:
        if self.llm.available:
            try:
                return self._evaluate_with_llm(requirements, pr_data, code_summary)
            except Exception:
                pass
        return self._evaluate_with_rules(requirements, pr_data)

    def _evaluate_with_llm(
        self,
        requirements: list[Requirement],
        pr_data: PRData,
        code_summary: str,
    ) -> list[RequirementEvaluation]:
        system = (
            "You are a strict software requirement evaluator. "
            "Classify each requirement as PASS, PARTIAL, or FAIL."
        )

        requirements_text = "\n".join(f"{req.id}. {req.text}" for req in requirements)
        diff_preview = "\n\n".join(
            f"File: {f.filename}\nPatch:\n{f.patch[:1200]}" for f in pr_data.files[:20]
        )

        user = (
            "Return JSON object with key 'results' where each item has: "
            "requirement_id (int), status (PASS|PARTIAL|FAIL), reasoning (str), "
            "evidence_file (str or null), evidence_line (int or null), confidence (0..1).\n\n"
            f"Requirements:\n{requirements_text}\n\n"
            f"Code Summary:\n{code_summary}\n\n"
            f"PR Diff:\n{diff_preview}"
        )

        output = self.llm.ask_json(system, user)
        results = output.get("results", [])

        by_id = {req.id: req for req in requirements}
        evaluations: list[RequirementEvaluation] = []
        for item in results:
            req_id = int(item.get("requirement_id"))
            req = by_id.get(req_id)
            if not req:
                continue
            status = str(item.get("status", "PARTIAL")).upper()
            if status not in {"PASS", "PARTIAL", "FAIL"}:
                status = "PARTIAL"

            confidence = float(item.get("confidence", 0.5))
            confidence = max(0.0, min(1.0, confidence))

            evaluations.append(
                RequirementEvaluation(
                    requirement_id=req.id,
                    requirement_text=req.text,
                    status=RequirementStatus(status),
                    reasoning=str(item.get("reasoning", "No reasoning provided")).strip(),
                    evidence_file=item.get("evidence_file"),
                    evidence_line=item.get("evidence_line"),
                    confidence=confidence,
                )
            )

        if not evaluations:
            raise ValueError("No LLM evaluations returned")

        evaluations.sort(key=lambda x: x.requirement_id)
        return evaluations

    def _evaluate_with_rules(
        self,
        requirements: list[Requirement],
        pr_data: PRData,
    ) -> list[RequirementEvaluation]:
        evaluations: list[RequirementEvaluation] = []

        for req in requirements:
            req_terms = self._keywords(req.text)
            best_match = None
            best_score = 0.0

            for file_change in pr_data.files:
                searchable = f"{file_change.filename}\n{file_change.patch}".lower()
                hits = sum(1 for term in req_terms if term in searchable)
                score = hits / max(len(req_terms), 1)
                if score > best_score:
                    best_score = score
                    best_match = file_change

            if best_score >= 0.7:
                status = RequirementStatus.PASS
            elif best_score >= 0.3:
                status = RequirementStatus.PARTIAL
            else:
                status = RequirementStatus.FAIL

            evidence_line = None
            evidence_file = None
            if best_match:
                evidence_file = best_match.filename
                evidence_line = self._guess_line(best_match.patch, req_terms)

            reasoning = (
                f"Matched {best_score:.0%} of requirement keywords against PR patches."
            )

            evaluations.append(
                RequirementEvaluation(
                    requirement_id=req.id,
                    requirement_text=req.text,
                    status=status,
                    reasoning=reasoning,
                    evidence_file=evidence_file,
                    evidence_line=evidence_line,
                    confidence=min(0.95, max(0.2, best_score)),
                )
            )

        return evaluations

    def _keywords(self, text: str) -> list[str]:
        words = re.findall(r"[a-zA-Z0-9_]{4,}", text.lower())
        stop_words = {
            "that",
            "with",
            "from",
            "have",
            "this",
            "when",
            "then",
            "user",
            "able",
            "should",
        }
        filtered = [word for word in words if word not in stop_words]
        return filtered[:10] or words[:5]

    def _guess_line(self, patch: str, terms: list[str]) -> int | None:
        if not patch:
            return None
        for idx, line in enumerate(patch.splitlines(), start=1):
            lower = line.lower()
            if any(term in lower for term in terms):
                return idx
        return None
