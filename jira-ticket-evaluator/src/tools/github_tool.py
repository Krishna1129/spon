from __future__ import annotations

import re

import requests

try:
    from src.models.schemas import PRData, PRFileChange
except ImportError:
    from models.schemas import PRData, PRFileChange


class GitHubTool:
    PR_URL_PATTERN = re.compile(r"https://github\.com/([^/]+)/([^/]+)/pull/(\d+)")

    def __init__(self, token: str, timeout: int = 30) -> None:
        self.token = token
        self.timeout = timeout

    def parse_pr_url(self, pr_url: str) -> tuple[str, str, int]:
        match = self.PR_URL_PATTERN.match(pr_url)
        if not match:
            raise ValueError(f"Invalid GitHub PR URL: {pr_url}")
        owner, repo, number = match.groups()
        return owner, repo, int(number)

    def fetch_pr_data(self, pr_url: str) -> PRData:
        owner, repo, pull_number = self.parse_pr_url(pr_url)
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        pr_response = requests.get(
            f"https://api.github.com/repos/{owner}/{repo}/pulls/{pull_number}",
            headers=headers,
            timeout=self.timeout,
        )
        pr_response.raise_for_status()
        pr_json = pr_response.json()

        files_response = requests.get(
            f"https://api.github.com/repos/{owner}/{repo}/pulls/{pull_number}/files",
            headers=headers,
            timeout=self.timeout,
        )
        files_response.raise_for_status()
        files_json = files_response.json()

        commits_response = requests.get(
            f"https://api.github.com/repos/{owner}/{repo}/pulls/{pull_number}/commits",
            headers=headers,
            timeout=self.timeout,
        )
        commits_response.raise_for_status()
        commits_json = commits_response.json()

        files = [
            PRFileChange(
                filename=file_item.get("filename", ""),
                patch=file_item.get("patch", ""),
                additions=file_item.get("additions", 0),
                deletions=file_item.get("deletions", 0),
            )
            for file_item in files_json
        ]

        commit_messages = [
            item.get("commit", {}).get("message", "")
            for item in commits_json
            if item.get("commit")
        ]

        return PRData(
            pr_url=pr_url,
            title=pr_json.get("title", ""),
            body=pr_json.get("body", "") or "",
            commit_messages=commit_messages,
            files=files,
        )
