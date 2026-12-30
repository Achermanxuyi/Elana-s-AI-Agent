# Local AI Agent

A local-first AI agent built with Python, LangGraph, LM Studio, FastAPI, and n8n. It routes tasks to separate coding, job-seeking, and research specialists. LM Studio serves the language model locally; n8n provides a visual workflow interface and calls the local Python API.

The current version runs a task through the workflow and saves graph checkpoints in a local SQLite database. It does not yet include browser automation, mid-run pause/resume controls, or separate models per specialist.

## Required software and environment configuration

### Required software

- Windows 10 or 11
- Python 3.12
- Anaconda or Miniconda
- Git
- LM Studio
- Docker Desktop
- n8n self-hosted in Docker

### Environment variables

Create a local .env file from .env.example. Set these values before starting the Python API:

~~~dotenv
LMSTUDIO_BASE_URL=http://127.0.0.1:1234/v1
LMSTUDIO_MODEL=qwen/qwen4-35b-a3b
LMSTUDIO_API_KEY=lm-studio-local-placeholder
AGENT_API_KEY=replace-with-a-random-secret
~~~

Use a model ID returned by LM Studio at /v1/models. If LM Studio authentication is enabled, replace the placeholder with its API token. Generate AGENT_API_KEY with:

~~~powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
~~~

Keep .env private and do not commit it. No paid AI API is required. Job browsing, when added, will need internet access.

## Architecture

~~~mermaid
flowchart LR
    User[User in n8n chat or workflow] --> N8N[n8n local Docker UI]
    N8N -->|POST /tasks| API[FastAPI on Windows]
    API --> Graph[LangGraph dispatcher]
    Graph --> Coding[Coding specialist]
    Graph --> Jobs[Job seeking specialist]
    Graph --> Research[Research and writing specialist]
    Coding --> Model[LM Studio local API]
    Jobs --> Model
    Research --> Model
    Graph --> DB[(Local SQLite checkpoints)]
    API --> N8N
~~~

- **LM Studio** serves the local model through its OpenAI-compatible API.
- **LangGraph** dispatches each request to a specialist.
- **FastAPI** exposes the workflow to n8n over localhost.
- **n8n Community Edition** provides the visual workflow UI.
- **SQLite** stores LangGraph checkpoints in the repository folder. The database file is ignored by Git.

The current specialist branches use the same model configured in LM Studio. Model selection can be specialized later after evaluating each branch.

## 1. Install and configure LM Studio

1. Install LM Studio and download a model that fits your machine.
2. Load the model.
3. Open the Developer tab and start the server on port 1234.
4. Keep the server available on localhost; do not enable network sharing unless you specifically need it.
5. Check the model IDs returned by:

   ~~~powershell
   Invoke-RestMethod "http://127.0.0.1:1234/v1/models"
   ~~~

Use an ID from that response exactly in LMSTUDIO_MODEL. For example, this project has used:

~~~dotenv
LMSTUDIO_BASE_URL=http://127.0.0.1:1234/v1
LMSTUDIO_MODEL=qwen/qwen4-35b-a3b
~~~

If that model is too slow or does not fit your available memory, choose another chat model exposed by your LM Studio server. The embedding model is not used for ordinary chat in this version.

LM Studio does not require an API token by default. If authentication is disabled in LM Studio, use a placeholder value for LMSTUDIO_API_KEY. If authentication is enabled, create a token in LM Studio Server Settings and put that token in your local .env file.

## 2. Create the project environment

Clone this repository, or open the folder where you created it. From PowerShell, change to the project root:

~~~powershell
Set-Location "D:\path\to\your\repository"
~~~

Create and activate an isolated Conda environment:

~~~powershell
conda create --name ai_agent python=3.12 pip -y
conda activate ai_agent
~~~

Install the Python packages:

~~~powershell
python -m pip install --upgrade pip
python -m pip install langgraph langchain-openai langgraph-checkpoint-sqlite python-dotenv openai fastapi "uvicorn[standard]"
~~~

If PowerShell cannot find conda, run conda init powershell, close the terminal, and open a new PowerShell terminal before activating the environment.

## 3. Configure local environment variables

Copy the example file:

~~~powershell
Copy-Item .env.example .env
~~~

Edit .env and set the local LM Studio details:

~~~dotenv
LMSTUDIO_BASE_URL=http://127.0.0.1:1234/v1
LMSTUDIO_MODEL=qwen/qwen4-35b-a3b
LMSTUDIO_API_KEY=lm-studio-local-placeholder
AGENT_API_KEY=replace-with-a-random-secret
~~~

Generate a random API token for AGENT_API_KEY with:

~~~powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
~~~

If LM Studio authentication is enabled, replace LMSTUDIO_API_KEY with the LM Studio token. If it is disabled, the placeholder is sufficient for the OpenAI-compatible Python client.

Keep .env private. The repository .gitignore excludes .env and the local SQLite database. Do not commit secrets or paste tokens into issue reports.

## 4. Run the simple local model connection

With the Conda environment active and the LM Studio server running:

~~~powershell
python .\src\local_chat.py
~~~

Expected output is a short response from the model, for example:

~~~text
Local model connection works.
~~~

## 5. Start the local Python API

The API runs on port 8000. Start it from the project root:

~~~powershell
python -m uvicorn ai_agent.api:app --app-dir src --host 0.0.0.0 --port 8000
~~~

Leave this PowerShell window open while using n8n. The 0.0.0.0 bind allows Docker Desktop to connect to the Windows host. The task endpoint requires the AGENT_API_KEY header.

Check the health endpoint from another PowerShell window:

~~~powershell
Invoke-RestMethod "http://127.0.0.1:8000/health"
~~~

Expected response:

~~~text
status
------
ok
~~~

The local API documentation is available at:

http://127.0.0.1:8000/docs

### Optional direct API request from PowerShell

Set the token to the value in your .env file, then send a task:

~~~powershell
$headers = @{ "X-Agent-Token" = "paste-your-local-agent-token-here" }
$body = @{ task = "Help me plan a Python script that renames files in a folder." } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/tasks" -Headers $headers -ContentType "application/json" -Body $body
~~~

The response contains task_id, specialist, and answer.

## 6. Deploy and run n8n with Docker

Create the named volume once. If it already exists, Docker will keep using it:

~~~powershell
docker volume create n8n_data
~~~

To run n8n in the foreground with the same command used for the initial deployment:

~~~powershell
docker run -it --rm --name n8n -p 5678:5678 -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n
~~~

Open http://localhost:5678 in your browser. Leave the PowerShell window open while using n8n. Stop this foreground container with Ctrl+C. Because the command includes --rm, Docker removes the container when it stops. The n8n data remains in the n8n_data volume. Run the same docker run command again next time.

### Optional background mode

If you prefer to start and stop n8n with Docker commands, first stop any foreground n8n container with Ctrl+C. Then start a detached container without --rm:

~~~powershell
docker run -d --name n8n -p 5678:5678 -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n
~~~

Use these commands to stop, start, and view logs:

~~~powershell
docker stop n8n
docker start n8n
docker logs -f n8n
~~~

Do not run the detached command while another container named n8n is still active. The named volume keeps the n8n configuration and workflows when the container is stopped or recreated.

## 7. Connect n8n to the local API

The n8n process runs in a Docker container. In a container, localhost refers to that container, not Windows. Docker Desktop provides host.docker.internal for services running on the Windows host.

Create an n8n workflow with:

~~~text
Manual Trigger → HTTP Request
~~~

Configure the HTTP Request node:

- Method: POST
- URL: http://host.docker.internal:8000/tasks
- Send Body: enabled
- Body Content Type: JSON
- Header name: X-Agent-Token
- Header value: the same value as AGENT_API_KEY in .env

Use a JSON body like:

~~~json
{
  "task": "Help me plan a Python script that renames files in a folder."
}
~~~

Run the workflow. The HTTP Request node should return a JSON object with a task ID, the assigned specialist, and its answer.

Do not use localhost:8000 as the URL inside n8n. Use host.docker.internal:8000.

## 8. Make the n8n output easier to read

To add a Markdown-formatted field to the execution result, add a Code node after the HTTP Request node. Set the Code node to Run Once for All Items and use:

~~~javascript
const result = $input.first().json;

const markdown = [
  "# Task result",
  "",
  "**Task ID:** " + (result.task_id ?? "not provided"),
  "**Assigned specialist:** " + (result.specialist ?? "not provided"),
  "",
  "## Response",
  "",
  result.answer ?? "No answer was returned.",
].join("\n");

return [
  {
    json: {
      ...result,
      markdown,
    },
  },
];
~~~

This adds a markdown field to the node output. The n8n execution inspector still shows structured output; for a chat-style interface, use a Chat Trigger with Response Mode set to Using Response Nodes, then send the response through a Chat node. Set the Chat node message to:

~~~text
{{$json.answer}}
~~~

## Current workflow behavior

The dispatcher chooses one of these branches:

- **coding**: gives coding guidance; it does not edit project files or run commands.
- **job_search**: gives job-seeking guidance; it does not control a browser or search job boards yet.
- **research**: responds to research and writing requests.

LangGraph writes checkpoints to agent_checkpoints.sqlite. The current API runs tasks to completion. A saved checkpoint database is not yet a user-facing pause/resume feature.

## Troubleshooting

### The Python API cannot connect to LM Studio

- Confirm LM Studio has a model loaded and its server is started.
- Check the port shown in LM Studio Server Settings.
- Confirm LMSTUDIO_BASE_URL includes /v1, for example http://127.0.0.1:1234/v1.
- Confirm LMSTUDIO_MODEL exactly matches an ID returned by /v1/models.
- If LM Studio authentication is enabled, update LMSTUDIO_API_KEY.

### n8n reports a connection error

- Confirm the FastAPI terminal is still running.
- Confirm the URL in n8n is http://host.docker.internal:8000/tasks.
- Check that Windows Firewall permits Docker Desktop to reach the local service.
- Confirm the API is running with --host 0.0.0.0.

### The API returns 401

The X-Agent-Token request header must exactly match AGENT_API_KEY in the project .env file.

### The workflow is slow

The local model's size, quantization, context length, and GPU offloading affect response time. Try another model ID available from LM Studio if needed.

## Security and privacy

- LM Studio inference is local when the base URL points to localhost.
- n8n reaches the FastAPI server through Docker Desktop's host.docker.internal address.
- The FastAPI task endpoint requires a shared token.
- Do not forward port 8000 from your router or expose the service publicly.
- Job-search browsing is not implemented in the current workflow. When added, browser pages must be treated as untrusted input, and applications or messages should require user approval.

## Planned next steps

1. Add visible Playwright browser support for public job searches.
2. Add a pause/resume API and UI using persistent LangGraph task IDs.
3. Evaluate separate local models for coding, job seeking, and research.
4. Add controlled project file tools for coding tasks.
5. Add human approval before actions such as submitting applications.

