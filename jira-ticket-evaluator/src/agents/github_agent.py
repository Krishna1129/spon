from __future__ import annotations

import os

try:
    from src.models.schemas import PRData
    from src.tools.github_tool import GitHubTool
except ImportError:
    from models.schemas import PRData
    from tools.github_tool import GitHubTool


class GitHubPRRetrievalAgent:
    def __init__(self) -> None:
        token = os.getenv("GITHUB_TOKEN", "")
        self.github_tool = GitHubTool(token=token) if token else None

    def fetch_pr(self, pr_url: str) -> PRData:
        if not self.github_tool:
            raise RuntimeError("GitHub token is not configured")
        return self.github_tool.fetch_pr_data(pr_url)
