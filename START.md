
---

You are a senior systems engineer and AI agent architect.

Your task is to implement a **minimal multi-agent autonomous system in Python (500–700 lines)**.

The system should simulate a small AI team that can plan tasks, research information, write code, and review it.

The design should prioritize **simplicity, robustness, and long-running operation**.

Do NOT use heavy frameworks (LangChain, CrewAI, Autogen, etc).
Use only standard Python libraries and minimal dependencies.

The system should work with **any LLM backend** (Ollama, OpenRouter, OpenAI etc).

The architecture must follow the specification below.

---

# GOAL

Implement a minimal **multi-agent development system** with the following roles:

lead-agent
planner-agent
research-agent
coder-agent
reviewer-agent
watchdog-agent

Each agent runs as a **separate process**.

Agents communicate via a **filesystem task queue**.

The system must be robust enough to run continuously.

---

# SYSTEM ARCHITECTURE

The system should use a **file-based actor model**.

Agents read tasks from a shared directory and write results back.

Directory structure:

```
workspace/
    queue/
        tasks/
        results/
    memory/
        runtime/
        session/
        knowledge/
    logs/
    project/
    agents/
```

Task files are JSON objects.

Example task:

```
{
  "id": "task-123",
  "type": "plan",
  "payload": "implement simple REST authentication",
  "status": "new",
  "depth": 0,
  "retries": 0,
  "max_retries": 3,
  "ttl": 3600
}
```

State transitions:

```
new → running → done
new → running → retry
new → running → failed
```

Agents must update task status safely.

---

# CORE COMPONENTS

Implement the following core modules.

### task_queue.py

Responsibilities:

* create tasks
* list tasks
* update tasks
* atomic task locking
* move completed tasks to results

Use JSON files and file renaming for locking.

---

### llm_adapter.py

Provide a simple interface:

```
class LLM:
    generate(prompt: str) -> str
```

Support:

* Ollama HTTP API
* optional OpenRouter endpoint

Make backend configurable via environment variables.

---

### agent_base.py

Abstract base class for all agents.

Responsibilities:

* polling loop
* task filtering
* error handling
* retries
* logging

Methods:

```
can_handle(task)
run_task(task)
loop()
```

---

### planner_agent.py

Input task type:

```
plan
```

Responsibilities:

* decompose task
* generate subtasks

Expected output:

```
research
code
review
```

Use LLM to produce a JSON list of tasks.

---

### research_agent.py

Handles:

```
research
```

Responsibilities:

* research topic using LLM
* produce summary
* generate code tasks if necessary

---

### coder_agent.py

Handles:

```
code
```

Responsibilities:

* generate Python code
* write files to:

```
workspace/project/
```

Must avoid overwriting files without confirmation.

---

### reviewer_agent.py

Handles:

```
review
```

Responsibilities:

* read code
* detect issues
* generate improvement suggestions

---

### watchdog_agent.py

Responsibilities:

* detect stuck tasks
* restart expired tasks
* mark tasks as failed if retries exceeded

---

# SYSTEM RUNNER

Create a main script:

```
run_system.py
```

Responsibilities:

* initialize queue
* start agents
* spawn processes

Example agents:

```
planner
research
coder
reviewer
watchdog
```

Use Python multiprocessing.

---

# ROBUSTNESS REQUIREMENTS

Implement the following safety features:

### Task TTL

If task runs longer than TTL:

```
status → retry
```

### Retry limit

If retries exceed limit:

```
status → failed
```

### Idempotent tasks

Agents must not corrupt state if restarted.

### Logging

All events must be written to:

```
logs/events.jsonl
```

Format:

```
{
  "timestamp": "...",
  "agent": "...",
  "event": "...",
  "task_id": "..."
}
```

---

# MEMORY SYSTEM

Implement a simple memory layout.

runtime memory:

```
memory/runtime
```

session memory:

```
memory/session
```

knowledge memory:

```
memory/knowledge
```

Agents may read/write these files.

Do not implement vector databases.

Plain text files only.

---

# MINIMAL DEPENDENCIES

Allowed libraries:

```
requests
dataclasses
pathlib
json
multiprocessing
time
os
```

Do NOT add heavy dependencies.

---

# EXPECTED OUTPUT

Generate a full project structure.

Files should include:

```
task_queue.py
llm_adapter.py
agent_base.py
planner_agent.py
research_agent.py
coder_agent.py
reviewer_agent.py
watchdog_agent.py
run_system.py
```

Also generate:

```
README.md
requirements.txt
```

The final codebase should be around **500-700 lines total**.

Focus on:

* clarity
* modularity
* reliability

---

# IMPORTANT CONSTRAINTS

Do NOT implement:

* LangChain
* vector databases
* Docker
* Kubernetes
* complex orchestration

This is a **minimal research prototype**.

The system should run with:

```
python run_system.py
```

---

# FINAL STEP

After generating the code:

1. verify imports
2. verify folder creation
3. verify agents start correctly
4. provide instructions to run the system

---

Generate the full implementation.

---

