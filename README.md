# Autonomous 3D Navigation Agent

Vavetek technical assessment: a point drone navigates axis-aligned 3D scenes from natural-language requests. An LLM selects tools; route generation, metrics, and validation are deterministic Python code.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env
```

Set `LLM_PROVIDER` in `.env` to `openai`, `ollama`, or `stub` (offline tests and scripted runs).

## Run

```bash
python run.py --scene datasets/case_a.json --request "Find three routes and recommend the shortest." --out results/result_A.json
```

With session state (Case B sequence):

```bash
python run.py --scene datasets/case_a.json --request "Find three routes and recommend the shortest." --out results/result_A.json --session results/session.json
python run.py --scene datasets/case_a.json --request "Use case B obstacles and limit altitude to 4 m." --out results/result_B.json --session results/session.json
python run.py --scene datasets/case_a.json --request "Now find the route with the greatest clearance among the feasible routes." --out results/result_B_clearance.json --session results/session.json
```

Case C (infeasible):

```bash
python run.py --scene datasets/case_c.json --request "Find three routes and recommend the shortest." --out results/result_C.json
```

Exit code is `0` whenever a result file is written (including `infeasible` and `error`).

## Test

```bash
set LLM_PROVIDER=stub
python -m pytest tests/ -q
```

Covers: successful Case A run, invalid straight route (unit), infeasible Case C, malformed scene JSON, simulated tool failure, and session Case B flow.

## Architecture

```mermaid
flowchart TB
  CLI[run.py] --> Agent[nav_agent.agent]
  Agent --> LLM[LLM provider]
  LLM --> Tools[ToolContext]
  Tools --> Session[session.py]
  Tools --> Gen[generate.py]
  Tools --> Val[validate.py]
  Tools --> Inf[infeasible.py]
  Tools --> Plan[planner.py]
  Plan --> Out[result_builder.py]
  Agent --> Logs[logs/*.jsonl]
```

Tools exposed to the model: `interpret_request`, `check_infeasibility`, `generate_route_candidates`, `finalize_result`. Planning attempts count calls to `generate_route_candidates`; failed tool calls retry up to three times.

Session file JSON fields: `scene_dir`, `scene_id`, bounds, start, goal, altitude, distance, clearance, obstacles, preference. After “use case B obstacles”, `scene_id` becomes `B` while start, goal, bounds, distance, and clearance are retained from the prior session.

## Assumptions and limitations

- Detours use analytic bypass geometry (diagonal legs around obstacle faces), not hard-coded coordinates for public cases.
- Segment clearance uses point-to-box distance with dense sampling along each segment for the minimum; distinctness follows the PDF sampling rule (0.02 m, 1.5 m separation, both directions).
- `LLM_PROVIDER=stub` runs a fixed tool-call script through the same agent loop as OpenAI/Ollama; production providers need keys or a local Ollama model.
- Rounding: metrics reported with three decimal places via Python `round(..., 3)`.
- Extra generator strategies activate only if the default set cannot find three distinct valid routes.

## Project docs

- [docs/SPEC_LOCK.md](docs/SPEC_LOCK.md) — assignment requirements
- [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) — implementation notes
- [docs/RULES.md](docs/RULES.md) — git commit rules
- [docs/OPEN.md](docs/OPEN.md) — resolved decisions at implementation time