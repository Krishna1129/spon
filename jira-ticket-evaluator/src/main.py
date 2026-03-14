from __future__ import annotations

import os
from typing import Any, TypedDict

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from langgraph.graph import END, StateGraph
from pydantic import ValidationError

try:
	from src.agents.code_analysis_agent import CodeAnalysisAgent
	from src.agents.evaluation_agent import RequirementEvaluationAgent
	from src.agents.github_agent import GitHubPRRetrievalAgent
	from src.agents.jira_agent import JiraTicketParserAgent
	from src.agents.verdict_agent import VerdictGeneratorAgent
	from src.models.schemas import EvaluationRequest, EvaluationResponse, JiraTicket
except ImportError:
	from agents.code_analysis_agent import CodeAnalysisAgent
	from agents.evaluation_agent import RequirementEvaluationAgent
	from agents.github_agent import GitHubPRRetrievalAgent
	from agents.jira_agent import JiraTicketParserAgent
	from agents.verdict_agent import VerdictGeneratorAgent
	from models.schemas import EvaluationRequest, EvaluationResponse, JiraTicket

load_dotenv()


class WorkflowState(TypedDict, total=False):
	jira_ticket_id: str
	jira_ticket: JiraTicket
	requirements: list[dict[str, Any]]
	pr_url: str
	pr_data: dict[str, Any]
	code_summary: str
	evaluations: list[dict[str, Any]]
	result: dict[str, Any]
	error: str


jira_agent = JiraTicketParserAgent()
github_agent = GitHubPRRetrievalAgent()
code_agent = CodeAnalysisAgent()
evaluation_agent = RequirementEvaluationAgent()
verdict_agent = VerdictGeneratorAgent()


def jira_node(state: WorkflowState) -> WorkflowState:
	try:
		jira_ticket = state.get("jira_ticket")
		ticket_id = state.get("jira_ticket_id", "")
		if jira_ticket is None:
			if not ticket_id:
				raise ValueError("Either jira_ticket or jira_ticket_id must be provided")
			jira_ticket = jira_agent.fetch_ticket(ticket_id)

		requirements = jira_agent.extract_requirements(jira_ticket)
		state["jira_ticket"] = jira_ticket
		state["requirements"] = [item.model_dump() for item in requirements]
		return state
	except Exception as exc:
		state["error"] = f"Jira node failed: {exc}"
		return state


def github_node(state: WorkflowState) -> WorkflowState:
	if state.get("error"):
		return state
	try:
		pr_url = state.get("pr_url", "")
		if not pr_url:
			raise ValueError("pr_url is required")
		pr_data = github_agent.fetch_pr(pr_url)
		state["pr_data"] = pr_data.model_dump(mode="json")
		return state
	except Exception as exc:
		state["error"] = f"GitHub node failed: {exc}"
		return state


def code_analysis_node(state: WorkflowState) -> WorkflowState:
	if state.get("error"):
		return state
	try:
		try:
			from src.models.schemas import PRData
		except ImportError:
			from models.schemas import PRData

		pr_data = PRData.model_validate(state.get("pr_data", {}))
		summary = code_agent.analyze(pr_data)
		state["code_summary"] = summary
		return state
	except Exception as exc:
		state["error"] = f"Code analysis node failed: {exc}"
		return state


def evaluation_node(state: WorkflowState) -> WorkflowState:
	if state.get("error"):
		return state
	try:
		try:
			from src.models.schemas import PRData, Requirement
		except ImportError:
			from models.schemas import PRData, Requirement

		requirements = [Requirement.model_validate(item) for item in state.get("requirements", [])]
		pr_data = PRData.model_validate(state.get("pr_data", {}))
		code_summary = state.get("code_summary", "")

		evaluations = evaluation_agent.evaluate(requirements, pr_data, code_summary)
		state["evaluations"] = [item.model_dump() for item in evaluations]
		return state
	except Exception as exc:
		state["error"] = f"Evaluation node failed: {exc}"
		return state


def verdict_node(state: WorkflowState) -> WorkflowState:
	if state.get("error"):
		return state
	try:
		try:
			from src.models.schemas import RequirementEvaluation
		except ImportError:
			from models.schemas import RequirementEvaluation

		evaluations = [
			RequirementEvaluation.model_validate(item)
			for item in state.get("evaluations", [])
		]
		result = verdict_agent.generate(evaluations)
		state["result"] = result.model_dump()
		return state
	except Exception as exc:
		state["error"] = f"Verdict node failed: {exc}"
		return state


def build_workflow():
	graph = StateGraph(WorkflowState)
	graph.add_node("jira", jira_node)
	graph.add_node("github", github_node)
	graph.add_node("code_analysis", code_analysis_node)
	graph.add_node("evaluation", evaluation_node)
	graph.add_node("verdict", verdict_node)

	graph.set_entry_point("jira")
	graph.add_edge("jira", "github")
	graph.add_edge("github", "code_analysis")
	graph.add_edge("code_analysis", "evaluation")
	graph.add_edge("evaluation", "verdict")
	graph.add_edge("verdict", END)
	return graph.compile()


workflow = build_workflow()
app = FastAPI(title="Jira Ticket Evaluator", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
	return {"status": "ok"}


@app.post("/evaluate", response_model=EvaluationResponse)
def evaluate(request: EvaluationRequest) -> EvaluationResponse:
	initial_state: WorkflowState = {
		"jira_ticket_id": request.jira_ticket_id or "",
		"jira_ticket": request.jira_ticket,
		"pr_url": str(request.pr_url),
	}

	final_state = workflow.invoke(initial_state)
	if final_state.get("error"):
		raise HTTPException(status_code=400, detail=final_state["error"])

	result = final_state.get("result")
	if not result:
		raise HTTPException(status_code=500, detail="Workflow did not produce a result")

	try:
		return EvaluationResponse.model_validate(result)
	except ValidationError as exc:
		raise HTTPException(status_code=500, detail=f"Invalid result schema: {exc}") from exc


if __name__ == "__main__":
	import uvicorn

	host = os.getenv("HOST", "127.0.0.1")
	port = int(os.getenv("PORT", "8000"))
	uvicorn.run("main:app", host=host, port=port, reload=False)
