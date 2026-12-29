import os
from pathlib import Path
from typing import TypedDict

from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from openai import OpenAI


PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

client = OpenAI(
    base_url=os.environ["LMSTUDIO_BASE_URL"],
    api_key=os.environ["LMSTUDIO_API_KEY"],
)
model = os.environ["LMSTUDIO_MODEL"]


class TaskState(TypedDict, total=False):
    task: str
    specialist: str
    answer: str


def ask_model(system_prompt: str, user_prompt: str) -> str:
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content or ""


def dispatch(state: TaskState) -> dict:
    specialist = ask_model(
        "Choose the best specialist. Reply with exactly one word: "
        "coding, job_search, or research.",
        state["task"],
    ).strip().lower()

    if specialist not in {"coding", "job_search", "research"}:
        specialist = "research"

    return {"specialist": specialist}


def choose_branch(state: TaskState) -> str:
    return state["specialist"]


def coding_agent(state: TaskState) -> dict:
    answer = ask_model(
        "You are a coding specialist. Give a practical answer. "
        "Do not claim to have edited or run files.",
        state["task"],
    )
    return {"answer": answer}


def job_search_agent(state: TaskState) -> dict:
    answer = ask_model(
        "You are a job-seeking specialist. Help plan a job search or "
        "organize job information. You do not have browser access yet.",
        state["task"],
    )
    return {"answer": answer}


def research_agent(state: TaskState) -> dict:
    answer = ask_model(
        "You are a research and writing specialist. Give a clear, useful response.",
        state["task"],
    )
    return {"answer": answer}


builder = StateGraph(TaskState)
builder.add_node("dispatcher", dispatch)
builder.add_node("coding", coding_agent)
builder.add_node("job_search", job_search_agent)
builder.add_node("research", research_agent)

builder.add_edge(START, "dispatcher")
builder.add_conditional_edges(
    "dispatcher",
    choose_branch,
    {
        "coding": "coding",
        "job_search": "job_search",
        "research": "research",
    },
)
builder.add_edge("coding", END)
builder.add_edge("job_search", END)
builder.add_edge("research", END)


def run_task(task: str, task_id: str) -> dict:
    config = {"configurable": {"thread_id": task_id}}
    database_path = PROJECT_ROOT / "agent_checkpoints.sqlite"

    with SqliteSaver.from_conn_string(str(database_path)) as checkpointer:
        graph = builder.compile(checkpointer=checkpointer)
        result = graph.invoke({"task": task}, config)

    return {
        "task_id": task_id,
        "specialist": result["specialist"],
        "answer": result["answer"],
    }