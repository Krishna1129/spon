# Jira Ticket Evaluator

Jira Ticket Evaluator is a production-ready hackathon project that checks whether a GitHub pull request satisfies requirements in a Jira ticket.

## What It Does

Input:
- Jira ticket ID or raw Jira ticket payload (summary, description, acceptance criteria)
- GitHub PR URL

Output:
- Overall verdict: PASS, PARTIAL, or FAIL
- Per-requirement evaluations
- Evidence file and line hints
- Confidence score

## Tech Stack

- Python 3.11+
- FastAPI + Uvicorn
- OpenAI API
- LangChain (prompt templates)
- LangGraph (workflow orchestration)
- Requests
- Pydantic
- python-dotenv

## Multi-Agent Architecture

1. Jira Ticket Parser Agent ([src/agents/jira_agent.py](src/agents/jira_agent.py))
- Fetches Jira ticket from Jira REST API (`GET /rest/api/3/issue/{ticketId}`)
- Extracts requirements from summary, description, and acceptance criteria

2. GitHub PR Retrieval Agent ([src/agents/github_agent.py](src/agents/github_agent.py))
- Fetches PR metadata, changed files, patches, and commit messages using GitHub REST API
- Uses:
	- `GET /repos/{owner}/{repo}/pulls/{pull_number}`
	- `GET /repos/{owner}/{repo}/pulls/{pull_number}/files`
	- `GET /repos/{owner}/{repo}/pulls/{pull_number}/commits`

3. Code Analysis Agent ([src/agents/code_analysis_agent.py](src/agents/code_analysis_agent.py))
- Summarizes implemented functionality from PR diff

4. Requirement Evaluation Agent ([src/agents/evaluation_agent.py](src/agents/evaluation_agent.py))
- Compares requirements against code changes
- Produces PASS/PARTIAL/FAIL with reasoning and evidence

5. Verdict Generator Agent ([src/agents/verdict_agent.py](src/agents/verdict_agent.py))
- Aggregates all requirement results into final verdict and confidence

Workflow orchestration is implemented with LangGraph in [src/main.py](src/main.py).

## Project Structure

```
jira-ticket-evaluator/
	README.md
	requirements.txt
	.env.example
	src/
		main.py
		agents/
			jira_agent.py
			github_agent.py
			code_analysis_agent.py
			evaluation_agent.py
			verdict_agent.py
		tools/
			jira_tool.py
			github_tool.py
		models/
			schemas.py
	tests/
		test_generation.py
	examples/
		sample_jira_ticket.json
		sample_pr_diff.txt
```

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create environment file:

```bash
copy .env.example .env
```

4. Fill in credentials in `.env`:
- `OPENAI_API_KEY`
- `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`
- `GITHUB_TOKEN`

## Run API

```bash
python src/main.py
```

Or with uvicorn:

```bash
uvicorn src.main:app --host 127.0.0.1 --port 8000
```

## Run Flask UI

The project also includes a polished Flask web UI in [ui/app.py](ui/app.py).

Run it with:

```bash
python ui/app.py
```

Open:

```text
http://127.0.0.1:5000
```

Environment variables for UI server:
- `FLASK_HOST` (default: `127.0.0.1`)
- `FLASK_PORT` (default: `5000`)

## API Usage

Endpoint:
- `POST /evaluate`

Request body example:

```json
{
	"jira_ticket": {
		"summary": "Implement secure password reset",
		"description": "As a user, I want to reset my password when I forget it.",
		"acceptance_criteria": "1. User can request password reset via email.\n2. Reset email is sent with one-time token.\n3. Token expires in 10 minutes."
	},
	"pr_url": "https://github.com/owner/repo/pull/123"
}
```

Response example:

```json
{
	"verdict": "PARTIAL",
	"confidence": 0.78,
	"requirements": [
		{
			"requirement_id": 1,
			"requirement_text": "User can request password reset via email",
			"status": "PASS",
			"reasoning": "Reset email flow exists in changed auth handler.",
			"evidence_file": "auth/reset.py",
			"evidence_line": 18,
			"confidence": 0.9
		}
	],
	"notes": "PASS: 2, PARTIAL: 0, FAIL: 1, Total requirements: 3"
}
```

## Tests

```bash
pytest -q
```

The tests run in deterministic mode and do not require live Jira/GitHub/OpenAI credentials.

## Deploy On Render

This repository includes Render deployment files:
- [render.yaml](render.yaml)
- [Procfile](Procfile)
- [runtime.txt](runtime.txt)

### Option 1: Blueprint Deploy (Recommended)

1. Push this repository to GitHub.
2. In Render dashboard, click New + and select Blueprint.
3. Connect your repo and deploy using [render.yaml](render.yaml).
4. In Render environment variables, set:
- `OPENAI_API_KEY`
- `OPENAI_MODEL` (default is `gpt-4o-mini`)
- `JIRA_BASE_URL`
- `JIRA_EMAIL`
- `JIRA_API_TOKEN`
- `GITHUB_TOKEN`

### Option 2: Manual Web Service

1. In Render, create a new Web Service.
2. Build command:

```bash
pip install -r requirements.txt
```

3. Start command:

```bash
gunicorn ui.app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120
```

4. Add the same environment variables listed above.

After deploy, your service health endpoint is:
- `/health`
