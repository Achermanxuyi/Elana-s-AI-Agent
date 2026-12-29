import os
from typing import Literal, TypedDict

from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from openai import OpenAI


load_dotenv()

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
        system_prompt=(
            "Choose the best specialist for the task. "
            "Reply with exactly one word: coding, job_search, or research."
        ),
        user_prompt=state["task"],
    ).strip().lower()

    if specialist not in {"coding", "job_search", "research"}:
        specialist = "research"

    return {"specialist": specialist}


def choose_branch(state: TaskState) -> Literal["coding", "job_search", "research"]:
    return state["specialist"]  # type: ignore[return-value]


def coding_agent(state: TaskState) -> dict:
    answer = ask_model(
        "You are a coding specialist. Explain a practical next step. "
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


if __name__ == "__main__":
    task = input("Task: ").strip()
    if not task:
        raise SystemExit("Enter a task and try again.")

    task_id = input("Task ID (press Enter for a new task): ").strip()
    if not task_id:
        from uuid import uuid4

        task_id = str(uuid4())

    config = {"configurable": {"thread_id": task_id}}

    with SqliteSaver.from_conn_string("agent_checkpoints.sqlite") as checkpointer:
        graph = builder.compile(checkpointer=checkpointer)
        result = graph.invoke({"task": task}, config)

    print(f"\nTask ID: {task_id}")
    print(f"Assigned specialist: {result['specialist']}")
    print(f"\n{result['answer']}")