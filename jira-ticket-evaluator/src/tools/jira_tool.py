from __future__ import annotations

import requests

try:
    from src.models.schemas import JiraTicket
except ImportError:
    from models.schemas import JiraTicket


class JiraTool:
    def __init__(self, base_url: str, email: str, api_token: str, timeout: int = 30) -> None:
        self.base_url = base_url.rstrip("/")
        self.email = email
        self.api_token = api_token
        self.timeout = timeout

    def fetch_ticket(self, ticket_id: str) -> JiraTicket:
        url = f"{self.base_url}/rest/api/3/issue/{ticket_id}"
        response = requests.get(
            url,
            auth=(self.email, self.api_token),
            headers={"Accept": "application/json"},
            timeout=self.timeout,
        )
        response.raise_for_status()

        issue = response.json()
        fields = issue.get("fields", {})

        summary = fields.get("summary") or ""
        description = self._extract_text(fields.get("description"))
        acceptance_criteria = self._extract_acceptance_criteria(fields)

        return JiraTicket(
            ticket_id=ticket_id,
            summary=summary,
            description=description,
            acceptance_criteria=acceptance_criteria,
        )

    def _extract_acceptance_criteria(self, fields: dict) -> str:
        custom_candidates = [
            "customfield_acceptance_criteria",
            "customfield_10000",
            "customfield_10001",
        ]
        for key in custom_candidates:
            if key in fields and fields[key]:
                return self._extract_text(fields[key])

        description_text = self._extract_text(fields.get("description"))
        marker = "acceptance criteria"
        lower_text = description_text.lower()
        index = lower_text.find(marker)
        if index >= 0:
            return description_text[index:]

        return ""

    def _extract_text(self, value: object) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, dict):
            return self._extract_from_atlassian_doc(value).strip()
        if isinstance(value, list):
            return "\n".join(self._extract_text(item) for item in value if item is not None).strip()
        return str(value).strip()

    def _extract_from_atlassian_doc(self, node: dict) -> str:
        node_type = node.get("type")
        if node_type == "text":
            return node.get("text", "")

        content = node.get("content", [])
        if not isinstance(content, list):
            return ""

        parts: list[str] = []
        for child in content:
            parts.append(self._extract_from_atlassian_doc(child))

        glue = "\n" if node_type in {"paragraph", "heading", "listItem", "bulletList", "orderedList"} else ""
        return glue.join(part for part in parts if part)
