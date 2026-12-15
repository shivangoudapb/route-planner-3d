# 3D navigation planner

A point moves in straight lines inside a 3D box. You give a scene file and an English sentence. A language model reads the sentence and calls tools. The tools build paths, check them, and write one result file.

The model does not invent coordinates. It does not mark a path as valid. Code does that.

## Setup

```text
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env`. Do not commit it.

For an xAI Grok key:

```text
LLM_PROVIDER=openai
OPENAI_BASE_URL=https://api.x.ai/v1
OPENAI_API_KEY=your-key-here
OPENAI_MODEL=grok-4
```

`OPENAI_BASE_URL` can be any OpenAI-compatible host (Groq, OpenRouter, Ollama's `/v1`, and so on). Change the model name to the one that host expects. If `grok-4` is rejected, copy the model id from the xAI console into `OPENAI_MODEL`.

For a local Ollama model instead:

```text
LLM_PROVIDER=ollama
OLLAMA_HOST=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2
```

## Run

Case A:

```text
python run.py --scene datasets/case_a.json --request "Find three routes and recommend the shortest." --out results/result_A.json --session results/session.json
```

Same session, case B obstacles and a 4 m altitude cap:

```text
python run.py --scene datasets/case_a.json --request "Use case B obstacles and limit altitude to 4 m." --out results/result_B.json --session results/session.json
```

Same session, prefer clearance:

```text
python run.py --scene datasets/case_a.json --request "Now find the route with the greatest clearance among the feasible routes." --out results/result_B_clearance.json --session results/session.json
```

Case C, a fresh run:

```text
python run.py --scene datasets/case_c.json --request "Find three routes and recommend the shortest." --out results/result_C.json
```

The process exits 0 when the result file was written, including when the status is `infeasible` or `error`. Each run appends a JSON-lines log under `logs/`.

## Extra scenes

These are not part of the required submission runs. They check situations the three public cases do not cover. They use the stub, so no API key is needed.

```text
python run.py --scene datasets/extra/open.json --request "Find three routes and recommend the shortest." --out results/extra_open.json
python run.py --scene datasets/extra/blocked_start.json --request "Find three routes and recommend the shortest." --out results/extra_blocked_start.json
python run.py --scene datasets/extra/tight_distance.json --request "Find three routes and recommend the shortest." --out results/extra_tight_distance.json
python run.py --scene datasets/extra/low_ceiling.json --request "Find three routes and recommend the shortest." --out results/extra_low_ceiling.json
```

Set `LLM_PROVIDER=stub` in the environment for these, or they will call the model in `.env`.

| Scene | What is different | Expected status |
| --- | --- | --- |
| `open` | No obstacles | `partial`, 1 route, length 8 m |
| `blocked_start` | Start point is inside the box | `infeasible`, `START_OR_GOAL_INVALID` |
| `tight_distance` | Same box as case A, but the distance cap is 9 m | `not_found` |
| `low_ceiling` | Same box as case A, but the altitude cap is 3 m | `partial`, 2 side routes |

## Test

The tests do not call a live model. They set `LLM_PROVIDER=stub`.

```text
python -m pytest tests/ -q
```

That covers a successful case A run, an invalid straight path, an infeasible case C, a broken scene file, a tool that fails three times, and the case A then case B session.

## What calls what

```mermaid
flowchart TB
  runPy[run.py]
  model[Language model]
  tools[Tools]
  geometry[Path checks]
  runPy --> model
  model --> tools
  tools --> geometry
  tools --> resultFile[result.json]
```

`run.py` loads `.env`, the scene, and any session file, then asks the model one turn at a time.

The model can call:

- `update_constraints` — change preference, altitude, distance, clearance, or load another case's obstacles. Fields the sentence does not mention stay as they are.
- `check_infeasibility` — report a blocked room or an illegal start or goal.
- `generate_route_candidates` — one strategy, one planning attempt. The tool builds the points and checks every segment.
- `finalize_result` — rank whatever passed and write the status.

A normal run does not use the stub. `nav_agent/llm/stub.py` is only the stand-in for `pytest`.

## Files

- `run.py` — command line
- `nav_agent/agent.py` — model turn, tool call, tool result, next turn
- `nav_agent/tools.py` — the four tools
- `nav_agent/generate.py` — straight line and detours around obstacle faces
- `nav_agent/validate.py` — bounds, altitude, clearance, length
- `nav_agent/llm/openai_compat.py` — one HTTP call to `/chat/completions`

## Limits

- The drone is a point. Motion is straight segments between waypoints. There is no picture and no flight simulator.
- Detours are a fixed set of shapes computed from the obstacle boxes. Scene ids A, B, and C are not special-cased. A scene with a very different layout can come back `partial` or `not_found` when those shapes are not enough.
- When the altitude cap blocks a path over an obstacle, `detour_pos_y_high` flies the side path at that cap so it can count as a separate route.
- `results/` and `logs/sample_run.jsonl` are from a live run against `https://api.x.ai/v1`. The sample log is the case A run: the straight path is rejected, then three detours are accepted.
