from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from flask import Flask, render_template, request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.main import workflow
from src.models.schemas import JiraTicket

app = Flask(__name__)


def _build_state(form: dict[str, str]) -> dict[str, Any]:
    jira_ticket_id = form.get("jira_ticket_id", "").strip()
    summary = form.get("summary", "").strip()
    description = form.get("description", "").strip()
    acceptance_criteria = form.get("acceptance_criteria", "").strip()
    pr_url = form.get("pr_url", "").strip()

    jira_ticket = None
    if summary or description or acceptance_criteria:
        jira_ticket = JiraTicket(
            summary=summary,
            description=description,
            acceptance_criteria=acceptance_criteria,
        )

    return {
        "jira_ticket_id": jira_ticket_id,
        "jira_ticket": jira_ticket,
        "pr_url": pr_url,
    }


@app.get("/")
def index():
    return render_template("index.html", result=None, error=None)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/evaluate")
def evaluate():
    state = _build_state(request.form)

    if not state.get("pr_url"):
        return render_template(
            "index.html",
            result=None,
            error="GitHub PR URL is required.",
        )

    if not state.get("jira_ticket") and not state.get("jira_ticket_id"):
        return render_template(
            "index.html",
            result=None,
            error="Provide either Jira Ticket ID or Jira ticket text fields.",
        )

    try:
        output = workflow.invoke(state)
        if output.get("error"):
            return render_template("index.html", result=None, error=output["error"])

        result = output.get("result")
        if not result:
            return render_template(
                "index.html",
                result=None,
                error="No result returned from workflow.",
            )

        return render_template("index.html", result=result, error=None)
    except Exception as exc:
        return render_template("index.html", result=None, error=str(exc))


if __name__ == "__main__":
    host = os.getenv("FLASK_HOST", "0.0.0.0")
    port = int(os.getenv("PORT", os.getenv("FLASK_PORT", "5000")))
    app.run(host=host, port=port, debug=False)
