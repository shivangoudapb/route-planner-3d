# 3D navigation planner

Repository: https://github.com/shivangoudapb/route-planner-3d

A point moves in straight lines inside a 3D box. You pass a scene file and an English sentence. A language model reads the sentence and calls tools. The tools build the paths, check them, and write one `result.json`.

The model does not invent coordinates. The model does not decide that a path is valid. Code does that.

There is no picture of the drone and no flight simulator. "Running" it means one terminal command and one result file.

## What a run looks like

```mermaid
sequenceDiagram
  participant You
  participant Run as run.py
  participant Model
  participant Tools
  You->>Run: scene file, sentence, output path
  Run->>Model: sentence plus the constraints so far
  loop until finalize or 12 attempts
    Model->>Tools: one tool call
    Tools-->>Model: what passed, what failed, the numbers
  end
  Tools-->>Run: result.json
```

The four tools are:

1. `update_constraints` — change only what the sentence asks for: preference, altitude, distance, clearance, or "use case B obstacles".
2. `check_infeasibility` — report a wall that blocks the whole room, or a start or goal that is already illegal.
3. `generate_route_candidates` — one strategy, one planning attempt. Builds waypoints and checks every point on every segment.
4. `finalize_result` — rank the routes that passed and write the status. If fewer than 3 routes exist and unused strategies remain, this tool tells the model to keep going.

```mermaid
flowchart LR
  sentence[English sentence] --> model[Model]
  model --> update[update_constraints]
  model --> check[check_infeasibility]
  model --> generate[generate_route_candidates]
  model --> finalize[finalize_result]
  generate --> checks[bounds, altitude, clearance, length]
  finalize --> file[result.json]
```

## Case A, in the room

The room is 10 m on each side. Start is `(1, 5, 2)`. Goal is `(9, 5, 2)`. A box sits from x = 4 to 6 and y = 3 to 7, so the straight line hits it.

```text
y
10
 7.5   *--------*     path over the top side of the box
 7     |######|
 5   S |######| G     straight line, rejected
 3     |######|
 2.5   *--------*     path under the box
      1  4    6  9    x
```

A third path goes over the box in height when the altitude cap allows it. On case B the cap is 4 m, so that third path flies the upper side at 4 m instead of over the box.

## Setup

```text
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env`. Do not commit it. The commands below are for Command Prompt. In PowerShell, activate with `.venv\Scripts\Activate.ps1`.

Any OpenAI-compatible host works. This project was run with xAI:

```text
LLM_PROVIDER=openai
OPENAI_BASE_URL=https://api.x.ai/v1
OPENAI_API_KEY=your-key-here
OPENAI_MODEL=grok-4
```

If `grok-4` is rejected, put the model id from the xAI console in `OPENAI_MODEL`. Groq, OpenRouter, and similar hosts use the same three variables with their own URL and model name.

Local Ollama:

```text
LLM_PROVIDER=ollama
OLLAMA_HOST=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2
```

## Required runs

Delete `results\session.json` first if you want to repeat the case A then case B chain. The two case B commands must share that session file. Case C is a separate run.

```text
python run.py --scene datasets/case_a.json --request "Find three routes and recommend the shortest." --out results/result_A.json --session results/session.json
python run.py --scene datasets/case_a.json --request "Use case B obstacles and limit altitude to 4 m." --out results/result_B.json --session results/session.json
python run.py --scene datasets/case_a.json --request "Now find the route with the greatest clearance among the feasible routes." --out results/result_B_clearance.json --session results/session.json
python run.py --scene datasets/case_c.json --request "Find three routes and recommend the shortest." --out results/result_C.json
```

The process exits 0 whenever the result file was written, including `infeasible` and `error`. Each run also appends a log under `logs/`.

| Output | What the sentence asked | Result already in this repo |
| --- | --- | --- |
| `results/result_A.json` | Three routes, shortest | `ok`, 3 routes |
| `results/result_B.json` | Case B obstacles, altitude 4 m | `ok`, 3 routes, preference still shortest |
| `results/result_B_clearance.json` | Greatest clearance, same session | `ok`, 3 routes, preference `clearance` |
| `results/result_C.json` | Three routes on the wall scene | `infeasible`, the wall blocks the room |

`results/result_B.json` and `results/result_B_clearance.json` are both required. They are two sentences, not two copies of one run. `datasets/case_b.json` is the scene file those sentences load. `results/session.json` is only local state and is not part of the result set.

## Extra scenes

These are not the required runs. They cover an empty room, a start point inside a box, a distance cap that rejects every detour, and a ceiling too low to fly over the box.

In Command Prompt, force the offline stand-in so these do not call the API:

```text
set LLM_PROVIDER=stub
python run.py --scene datasets/extra/open.json --request "Find three routes and recommend the shortest." --out results/extra_open.json
python run.py --scene datasets/extra/blocked_start.json --request "Find three routes and recommend the shortest." --out results/extra_blocked_start.json
python run.py --scene datasets/extra/tight_distance.json --request "Find three routes and recommend the shortest." --out results/extra_tight_distance.json
python run.py --scene datasets/extra/low_ceiling.json --request "Find three routes and recommend the shortest." --out results/extra_low_ceiling.json
set LLM_PROVIDER=
```

| Scene | What is different | Expected status |
| --- | --- | --- |
| `open` | No obstacles | `partial`, 1 route, length 8 m |
| `blocked_start` | Start point is inside the box | `infeasible`, `START_OR_GOAL_INVALID` |
| `tight_distance` | Same box as case A, distance cap 9 m | `not_found` |
| `low_ceiling` | Same box as case A, altitude cap 3 m | `partial`, 2 side routes |

## Test

```text
python -m pytest tests/ -q
```

Tests set `LLM_PROVIDER=stub` themselves. They cover a successful case A run, an invalid straight path, case C, a broken scene file, a tool that fails three times, the case A then case B session, and the four extra scenes.

## Files

- `run.py` — command line. Loads `.env`.
- `nav_agent/agent.py` — one model turn, run the tool, send the result back, repeat.
- `nav_agent/tools.py` — the four tools.
- `nav_agent/generate.py` — straight line and detours computed from the obstacle faces.
- `nav_agent/validate.py` — bounds, altitude, clearance, length.
- `nav_agent/llm/openai_compat.py` — one HTTP call to `/chat/completions`.
- `nav_agent/llm/stub.py` — the fixed script used only by tests and when `LLM_PROVIDER=stub`.
- `logs/sample_run.jsonl` — a live case A trace: the straight path is rejected, then the detours are accepted.

## Limits

- The drone is a point. Motion is straight segments between waypoints.
- Scene ids are not special-cased. Paths are a fixed set of shapes around the boxes in the file. A very different layout can come back `partial` or `not_found`.
- `detour_pos_y_high` flies the upper side path at the altitude cap when that cap is at least 2 m above the cruise height. That is how case B gets a third route when flying over the box is illegal.
- The files in `results/` and `logs/sample_run.jsonl` are from a live run against `https://api.x.ai/v1`.
