from __future__ import annotations

try:
    from src.agents.llm_utils import LLMClient
    from src.models.schemas import PRData
except ImportError:
    from agents.llm_utils import LLMClient
    from models.schemas import PRData


class CodeAnalysisAgent:
    def __init__(self) -> None:
        self.llm = LLMClient()

    def analyze(self, pr_data: PRData) -> str:
        if self.llm.available:
            try:
                return self._analyze_with_llm(pr_data)
            except Exception:
                pass
        return self._analyze_with_rules(pr_data)

    def _analyze_with_llm(self, pr_data: PRData) -> str:
        system = "You summarize code diffs into implemented capabilities and notable gaps."
        snippets = []
        for file_change in pr_data.files[:25]:
            snippets.append(
                f"File: {file_change.filename}\n"
                f"Additions: {file_change.additions}, Deletions: {file_change.deletions}\n"
                f"Patch:\n{file_change.patch[:2000]}"
            )

        user = (
            "Analyze these pull request changes and return JSON with key 'summary' containing a concise implementation summary.\n\n"
            f"PR Title: {pr_data.title}\n"
            f"PR Body: {pr_data.body}\n"
            f"Commit Messages: {pr_data.commit_messages}\n\n"
            + "\n\n".join(snippets)
        )
        output = self.llm.ask_json(system, user)
        summary = str(output.get("summary", "")).strip()
        if not summary:
            raise ValueError("Empty summary")
        return summary

    def _analyze_with_rules(self, pr_data: PRData) -> str:
        lines: list[str] = []
        lines.append(f"PR title: {pr_data.title}")
        if pr_data.commit_messages:
            lines.append("Commits:")
            lines.extend(f"- {msg}" for msg in pr_data.commit_messages)

        lines.append("Changed files:")
        for file_change in pr_data.files:
            lines.append(
                f"- {file_change.filename} (+{file_change.additions}/-{file_change.deletions})"
            )

        return "\n".join(lines)
