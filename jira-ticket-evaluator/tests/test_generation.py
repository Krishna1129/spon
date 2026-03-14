from __future__ import annotations

from fastapi.testclient import TestClient

from src.agents.evaluation_agent import RequirementEvaluationAgent
from src.agents.verdict_agent import VerdictGeneratorAgent
from src.main import app, github_agent
from src.models.schemas import PRData, PRFileChange, Requirement, RequirementStatus


def test_rule_based_requirement_evaluation() -> None:
    requirements = [
        Requirement(id=1, text="User can request password reset via email"),
        Requirement(id=2, text="Token expires in 10 minutes"),
    ]

    pr_data = PRData(
        pr_url="https://github.com/example/repo/pull/1",
        title="Add password reset",
        files=[
            PRFileChange(
                filename="auth/reset.py",
                additions=12,
                deletions=1,
                patch=(
                    "+def request_password_reset(email):\n"
                    "+    token = create_one_time_token(email)\n"
                    "+    send_reset_email(email, token)\n"
                    "+TOKEN_TTL_MINUTES = 10\n"
                ),
            )
        ],
    )

    agent = RequirementEvaluationAgent()
    output = agent._evaluate_with_rules(requirements, pr_data)

    assert len(output) == 2
    assert output[0].status in {
        RequirementStatus.PASS,
        RequirementStatus.PARTIAL,
    }


def test_verdict_aggregation() -> None:
    requirements = [
        Requirement(id=1, text="A"),
        Requirement(id=2, text="B"),
    ]
    pr_data = PRData(
        pr_url="https://github.com/example/repo/pull/2",
        files=[PRFileChange(filename="a.py", patch="+ implement A")],
    )
    evaluations = RequirementEvaluationAgent()._evaluate_with_rules(requirements, pr_data)
    result = VerdictGeneratorAgent().generate(evaluations)

    assert result.verdict in {
        RequirementStatus.PASS,
        RequirementStatus.PARTIAL,
        RequirementStatus.FAIL,
    }
    assert 0.0 <= result.confidence <= 1.0


def test_api_evaluate_endpoint(monkeypatch) -> None:
    def fake_fetch_pr(_pr_url: str) -> PRData:
        return PRData(
            pr_url="https://github.com/example/repo/pull/3",
            title="Reset password flow",
            files=[
                PRFileChange(
                    filename="auth/reset_token.py",
                    additions=7,
                    deletions=0,
                    patch=(
                        "+def reset_password(email):\n"
                        "+    send_reset_email(email, token)\n"
                        "+TOKEN_EXPIRES_MINUTES = 10\n"
                    ),
                )
            ],
            commit_messages=["Implement reset token expiry"],
        )

    monkeypatch.setattr(github_agent, "fetch_pr", fake_fetch_pr)

    client = TestClient(app)
    response = client.post(
        "/evaluate",
        json={
            "jira_ticket": {
                "summary": "Password reset",
                "description": "Users can reset password",
                "acceptance_criteria": (
                    "1. User can reset password\n"
                    "2. Reset email sent\n"
                    "3. Token expires in 10 minutes"
                ),
            },
            "pr_url": "https://github.com/example/repo/pull/3",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["verdict"] in {"PASS", "PARTIAL", "FAIL"}
    assert isinstance(body["requirements"], list)
    assert "confidence" in body
