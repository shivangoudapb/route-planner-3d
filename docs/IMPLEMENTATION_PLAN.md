# Implementation plan

This plan is how the agent will be built after implementation is requested. It does not authorize writing code, installing dependencies, initializing git, or producing `results/` until that request.

Locked requirements are in [SPEC_LOCK.md](SPEC_LOCK.md). Unspecified choices are listed in [OPEN.md](OPEN.md) and are not decided here. Commit rules are in [RULES.md](RULES.md).

## Language

Python 3.10+ because the required command is `python run.py`. The PDF allows another language only if `run.py` is still the command. This project will not use a non-Python launcher.

## Layout to create when implementation starts

- `run.py` — argument parsing and process exit only.
- `nav_agent/` — scene load, session, geometry, validate, generate, rank, result writer, JSON-lines log, LLM client, agent loop.
- `tests/` — offline tests.
- `requirements.txt`, `.env.example`, `README.md`.
- `logs/` — sample run with one JSON object per event.
- `results/` — the four required outputs named in [SPEC_LOCK.md](SPEC_LOCK.md).

Existing assignment files stay as they are: the PDF, `datasets/`, `schema/result.schema.json`, and `examples/sample_result_case_a.json`.

Public scene ids are data. Generator and validator code must not branch on scene id `A`, `B`, or `C`.

## Validator

The PDF requires every point on a segment to be checked, not only waypoints. The method:

- Distance from each straight segment to each axis-aligned box is analytic.
- Bounds are analytic and inclusive.
- On a straight segment, the maximum `z` is the larger endpoint `z`. Altitude uses that value.
- `length_m` is the sum of Euclidean segment lengths.
- Clearance uses the PDF tolerance: distance `>= clearance` with tolerance `1e-6` m, and touching clearance is valid.
- Distinctness uses the PDF rule: both directions, points sampled every `0.02` m, separation `1.5` m. Do not replace that check with a different continuous definition.

`min_clearance_m` is the smallest analytic distance from any segment to any obstacle box.

How the third decimal is rounded is not specified beyond “report 3 decimals” and the grader tolerance of `±0.01` m. See [OPEN.md](OPEN.md).

## Route generator

Generators are deterministic functions of the scene fields.

First strategies:

- the straight segment from start to goal;
- detours whose offsets are computed from obstacle faces, clearance, bounds, and the altitude cap.

The detour families match the case A figure: around the obstacle in `+y`, in `-y`, and in `+z` when the altitude cap allows. Waypoint coordinates from `examples/sample_result_case_a.json` are not constants in code.

If those strategies do not yield three distinct valid routes on case A, add another deterministic strategy in a later commit. Do not special-case scene ids.

Whether the `1` m gap between O1 and O2 on case B yields a valid route is decided by the validator at implementation time. It is not pre-answered here.

## Agent loop

The model returns tool calls. The process executes only registered tools.

- The planning-attempt counter increments only when the route generator returns and its candidates are validated.
- A generator or tool exception is a failed tool call. It may be retried at most 3 times. It does not by itself increment the planning-attempt counter.
- If those retries are exhausted, write `status: error` and `error.code: TOOL_FAILURE`.

This is the reading of the PDF sentences “one attempt = one call to your route generator followed by validation of what it returned” and “a failed tool call may be retried at most 3 times.”

`LLM_PROVIDER` selects the provider with no code change. The configuration supports an OpenAI-compatible endpoint (base URL, model, and key from the environment) and a local Ollama model.

The stub LLM is an `LLM_PROVIDER` value used by tests so the same loop runs with a scripted tool sequence. Tests are not a separate path that skips the loop.

Exact tool names, JSON arguments, and prompt text are not specified by the PDF. They are listed in [OPEN.md](OPEN.md) and will be chosen when the loop is implemented. They must still satisfy the PDF: the model chooses tools, and generation, length, and validation stay in deterministic code.

## Infeasibility

Two proofs:

- Start or goal violates the constraints: `shortfall.code` `START_OR_GOAL_INVALID`, `kind` `proven`, `status` `infeasible`.
- An axis-aligned obstacle that, after clearance, blocks every path from start to goal inside the bounds: `shortfall.code` `WALL_SEPARATES_START_GOAL`, `kind` `proven`, `status` `infeasible`. Case C is the public instance of the wall case described in the PDF.

If neither proof applies and 12 attempts find no valid route, `status` is `not_found` with `shortfall.kind` `budget_exhausted` and `shortfall.code` `SEARCH_BUDGET_EXHAUSTED`.

Do not label a search miss as `infeasible`.

`partial` is used when 1 or 2 distinct valid routes exist. `shortfall.kind` is `proven` when more distinct routes cannot exist, and `budget_exhausted` when the search stopped. The matching codes are in the schema (`FEWER_DISTINCT_ROUTES_EXIST` or `SEARCH_BUDGET_EXHAUSTED`).

## Session

The PDF does not define the session file’s JSON shape. The implementation will store the current constraints and the scene directory so a named case such as “case B” can resolve to `case_b.json` in the `--scene` folder.

Behavior that is locked:

- If the session file exists, keep every constraint the new request does not change.
- The request “Use case B obstacles and limit altitude to 4 m.” replaces the obstacle set from `case_b.json` and sets the altitude cap to `4` m, and retains every other constraint.

Exact JSON keys, and what `scene_id` is after that partial update, are in [OPEN.md](OPEN.md).

## Tests

One documented command. Tests pass offline with the stubbed LLM. They cover:

- a successful run,
- an invalid route,
- an infeasible scene,
- malformed input,
- a simulated tool failure.

Assertions are schema validity, statuses, and constraint checks. Tests do not require the sample file’s waypoint coordinates.

Property checks on `datasets/case_a.json` require valid, distinct routes from the generator. They do not hardcode coordinates.

## Result files

When a configured provider is available, run the four commands from [SPEC_LOCK.md](SPEC_LOCK.md) and write:

- `results/result_A.json`
- `results/result_B.json`
- `results/result_B_clearance.json`
- `results/result_C.json`

The two case B outputs use the same `--session` file. Do not invent an API key. Do not commit `.env`. Which provider is available on this machine is open; see [OPEN.md](OPEN.md).

Also commit one sample log under `logs/` from a run that includes tool calls, retries, and validation outcomes.

## Commit slices

Each slice is one commit, and only after implementation is requested. Follow [RULES.md](RULES.md).

1. `git init` in this folder. The first commit is the planning docs only (`docs/SPEC_LOCK.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/RULES.md`, `docs/OPEN.md`).
2. Geometry, validation, distinctness, ranking, and unit tests that do not need an LLM.
3. Route generator strategies and tests on synthetic scenes, plus property checks on `datasets/case_a.json` (valid, distinct, not hardcoded coordinates).
4. Result writer against `schema/result.schema.json`, session behavior, and the CLI.
5. Agent loop, provider switch, stub provider, the five offline scenarios, and one test command documented in the README.
6. README, `.env.example`, and `requirements.txt`. Run the four required commands and commit `results/*.json` and one sample log under `logs/`.

Slice 6 depends on a configured provider. If none is available, stop before those runs and record that in the README limitations rather than fabricating outputs.
