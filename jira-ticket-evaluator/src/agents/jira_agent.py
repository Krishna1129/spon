from __future__ import annotations

import os
import re

from langchain_core.prompts import PromptTemplate

try:
    from src.agents.llm_utils import LLMClient
    from src.models.schemas import JiraTicket, Requirement
    from src.tools.jira_tool import JiraTool
except ImportError:
    from agents.llm_utils import LLMClient
    from models.schemas import JiraTicket, Requirement
    from tools.jira_tool import JiraTool


class JiraTicketParserAgent:
    def __init__(self) -> None:
        jira_url = os.getenv("JIRA_BASE_URL", "")
        jira_email = os.getenv("JIRA_EMAIL", "")
        jira_api_token = os.getenv("JIRA_API_TOKEN", "")

        self.jira_tool = None
        if jira_url and jira_email and jira_api_token:
            self.jira_tool = JiraTool(jira_url, jira_email, jira_api_token)

        self.llm = LLMClient()

    def fetch_ticket(self, ticket_id: str) -> JiraTicket:
        if not self.jira_tool:
            raise RuntimeError("Jira credentials are not configured")
        return self.jira_tool.fetch_ticket(ticket_id)

    def extract_requirements(self, ticket: JiraTicket) -> list[Requirement]:
        if self.llm.available:
            try:
                return self._extract_with_llm(ticket)
            except Exception:
                pass
        return self._extract_with_rules(ticket)

    def _extract_with_llm(self, ticket: JiraTicket) -> list[Requirement]:
        system = (
            "You are a strict requirement extraction agent. "
            "Extract concrete, testable requirements only."
        )
        prompt = PromptTemplate.from_template(
            "Extract requirements from this Jira ticket and return JSON with key 'requirements' "
            "as a list of strings.\n\n"
            "Summary:\n{summary}\n\n"
            "Description:\n{description}\n\n"
            "Acceptance Criteria:\n{acceptance_criteria}\n"
        )
        user = prompt.format(
            summary=ticket.summary,
            description=ticket.description,
            acceptance_criteria=ticket.acceptance_criteria,
        )
        output = self.llm.ask_json(system, user)

        req_items = output.get("requirements", [])
        requirements: list[Requirement] = []
        for idx, item in enumerate(req_items, start=1):
            text = str(item).strip()
            if text:
                requirements.append(Requirement(id=idx, text=text))

        if not requirements:
            raise ValueError("No requirements extracted")

        return requirements

    def _extract_with_rules(self, ticket: JiraTicket) -> list[Requirement]:
        raw = ticket.acceptance_criteria or ticket.description or ticket.summary
        lines = [line.strip(" -\t") for line in raw.splitlines() if line.strip()]

        bullet_like = [
            line
            for line in lines
            if re.match(r"^(\d+\.|[-*])\s*", line) or any(word in line.lower() for word in ["must", "should", "can", "when"])
        ]

        candidates = bullet_like if bullet_like else lines
        if not candidates:
            candidates = [ticket.summary]

        uniq: list[str] = []
        seen = set()
        for candidate in candidates:
            normalized = candidate.lower().strip()
            if normalized and normalized not in seen:
                seen.add(normalized)
                uniq.append(candidate)

        return [Requirement(id=index + 1, text=text) for index, text in enumerate(uniq[:10])]
