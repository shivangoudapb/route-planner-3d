# Spec lock

Requirements below are taken from `VAVETEK_Applicant_Assignment.pdf` and `schema/result.schema.json`. This file does not add behavior. If this file and the PDF or schema disagree, the PDF and schema win.

The sample in `examples/sample_result_case_a.json` is one valid answer. Its waypoint coordinates are not a required route.

## Objective

Build an agent that navigates a point drone from a start point to a goal in a bounded 3D space. The agent interprets natural-language instructions, calls deterministic tools to generate and validate routes, retries when a route is invalid, and recommends the best valid route.

No Revit, BIM, AEC, aviation, robotics, or real-world drone physics is required.

## Scene input

Scenes are JSON files. The agent must work for any scene in this format. The public cases must not be hard-coded.

Fields: `id`, `bounds`, `start`, `goal`, `max_altitude`, `max_distance`, `clearance`, `obstacles`, `preference`.

- Start and goal are `(x, y, z)` in metres.
- `bounds` is a box. Bounds are inclusive.
- Obstacles are axis-aligned boxes with `id`, `min`, and `max`.
- Constraints include maximum travel distance, maximum altitude, and minimum obstacle clearance.
- Preference is shortest route (default) or greatest clearance.

The agent interprets a natural-language request into a structured goal and constraints. That includes preference and changes such as a new altitude cap, distance limit, clearance, or obstacle set.

## Route rules

- The route is straight segments between consecutive waypoints.
- The first waypoint is the start. The last waypoint is the goal.
- At most 30 waypoints.
- Units are metres.

A route is valid only when every point of every segment:

- is inside the bounds (inclusive),
- has `z <= max_altitude`,
- is at Euclidean distance `>= clearance` from every obstacle box,
- and the total length is `<= max_distance`.

Tolerance is `1e-6` m. Touching the clearance exactly is valid.

Validation applies to entire path segments, not only waypoints. Checks are obstacle clearance, bounds, altitude, and maximum distance.

## Metrics

- `length_m` is the sum of segment lengths.
- `min_clearance_m` is the smallest distance from any point of the route to any obstacle box.
- Report 3 decimals. `±0.01` m is accepted.

## Distinct routes

Two routes are distinct if some point of one is at least `1.5` m away from every point of the other. The check runs in both directions, on points sampled every `0.02` m.

A route that only wiggles around another does not count. Aim clearly above `1.5` m.

## Ranking

- `shortest`: ascending length.
- `clearance`: descending minimum clearance.
- If primary values are within `0.001` m, they tie. Then use the other metric (more clearance for shortest, shorter length for clearance), then fewer waypoints, then lexicographic waypoint order.
- Rank 1 is the recommended route.

## Attempts

- At most 12 planning attempts per request.
- One attempt is one call to the route generator followed by validation of what it returned.
- One call may return many candidates.
- A failed tool call may be retried at most 3 times.
- The count is reported in the result. `max_attempts` is the constant `12`.

## Output

Every request writes one JSON file that validates against `schema/result.schema.json`.

Only routes that passed the agent's own validation may appear in `routes`. Rejected candidates may be listed in `rejected_routes`.

Required fields: `schema_version`, `scene_id`, `request`, `status`, `preference`, `constraints_applied`, `routes`, `recommended_route_id`, `attempts`, `max_attempts`, `explanation`.

- `schema_version` is `"1.0"`.
- `request` is the natural-language request exactly as received.
- `preference` is `shortest` or `clearance`, or `null` only when `status` is `error`.
- `constraints_applied` is null only when `status` is `error`. Otherwise it is the constraints actually used after any change the user asked for, with `start`, `goal`, `max_altitude`, `max_distance`, `clearance`, and `obstacle_ids`.
- `routes` contains only routes that passed validation, sorted by rank, at most 3.
- `recommended_route_id` is the id of the rank-1 route, or null when `routes` is empty.
- `explanation` quotes the computed metrics.

`shortfall` is required when `status` is `partial`, `infeasible`, or `not_found`. It has `kind` (`proven` or `budget_exhausted`), `code`, and `reason` (at least 10 characters).

`shortfall.code` is one of: `WALL_SEPARATES_START_GOAL`, `START_OR_GOAL_INVALID`, `DISTANCE_LIMIT`, `FEWER_DISTINCT_ROUTES_EXIST`, `SEARCH_BUDGET_EXHAUSTED`, `OTHER`.

`error` is required when `status` is `error`. It has `code` (`MALFORMED_INPUT`, `TOOL_FAILURE`, `LLM_FAILURE`, `OTHER`) and `message`.

### Statuses

| status | when | routes | shortfall.kind |
| --- | --- | --- | --- |
| `ok` | 3 distinct valid routes | 3 | not used |
| `partial` | 1–2 distinct valid routes; state whether more cannot exist or the search stopped | 1–2 | `proven` or `budget_exhausted` |
| `infeasible` | No valid route exists and this can be justified | 0 | `proven` |
| `not_found` | No valid route after 12 attempts and no proof of infeasibility | 0 | `budget_exhausted` |
| `error` | Malformed input, or a tool or LLM failure not recovered after bounded retries | 0 | `error` object instead |

Examples of a justified `infeasible` result from the PDF: an obstacle inflated by the clearance spans the whole cross-section of the allowed space between start and goal, or start or goal violate the constraints.

Honesty rule: never label an unvalidated route as valid. Report `infeasible` only when it is justified. Otherwise report `not_found`.

Each route object requires `id`, `rank` (1–3), `waypoints`, `length_m`, `min_clearance_m`, and `validation`. `validation.status` is `valid`. `validation.checks` has `obstacle_clearance`, `bounds`, `altitude`, and `distance`, each true.

Waypoints are 3-number points. A route has at least 2 and at most 30 waypoints.

Optional `rejected_routes` items include waypoints and `failed_checks` (`obstacle_clearance`, `bounds`, `altitude`, `distance`).

## Run interface

```text
python run.py --scene datasets/case_a.json --request "Find three routes and recommend the shortest." --out result.json [--session session.json]
```

- Exit code 0 whenever a result file was written, including `infeasible` and `error` results.
- One command, no manual steps.
- Python 3.10+ is recommended. Another language is fine if the command above still works (`run.py` may be a thin launcher).
- `--session` keeps state between calls. If the file exists, constraints from earlier requests are kept and the new request changes them.
- This is how “Use case B obstacles and limit altitude to 4 m.” works.
- “Case B” resolves to `case_b.json` in the folder of `--scene`.

## Agent behaviour

- Maintain task state: constraints, attempted routes, and validation results.
- Replan when a new obstacle appears or the user changes a constraint, keeping every constraint that was not changed.
- Handle invalid input and failed tool calls with bounded retries.
- Distinguish proven infeasibility from a search that ran out of attempts.
- Log each tool call, validation outcome, retry, and a short decision summary. One JSON line per event in `logs/` is fine.
- Route generation, length, and validation are done by deterministic code, never by the LLM.
- The LLM plans the task and chooses and calls tools. At least one LLM, with agent-driven tool selection. Not a fixed script with an LLM-written explanation.
- The LLM provider is selected by one configuration setting (for example `LLM_PROVIDER` in `.env`), with no code changes.
- The configuration supports an OpenAI-compatible endpoint (base URL, model, and key from environment variables) and a local Ollama model.
- No API keys anywhere in the project folder.

## Tests and docs

One documented command covers:

- a successful run,
- an invalid route,
- an infeasible scene,
- malformed input,
- a simulated tool failure.

Tests pass offline with a stubbed LLM.

Also required:

- `README.md` with setup, run, and test commands, an architecture or workflow diagram (image or Mermaid), assumptions, and known limitations.
- `requirements.txt` (or equivalent) and `.env.example`.

## Public cases

All coordinates and distances are in metres.

Common to all three scenes:

- bounds `(0,0,0)` to `(10,10,10)`
- start `(1,5,2)`
- goal `(9,5,2)`
- maximum distance `30` m
- clearance `0.5` m
- preference shortest

| Case | Altitude cap | Obstacles (min to max) | Expected behaviour |
| --- | --- | --- | --- |
| A | 9 m | O1 `(4,3,0)` to `(6,7,5)` | Several distinct feasible routes |
| B | 4 m | O1 `(4,3,0)` to `(6,7,5)`; O2 `(4,0,0)` to `(6,2,9)` | Replan around the restrictions |
| C | 9 m | wall `(4,0,0)` to `(6,10,10)` | No feasible route: report `infeasible` |

Write:

- Case A, request “Find three routes and recommend the shortest.” to `results/result_A.json`.
- Same session (`--session`): “Use case B obstacles and limit altitude to 4 m.” Replan and retain every other constraint. Write `results/result_B.json`.
- Then “Now find the route with the greatest clearance among the feasible routes.” Write `results/result_B_clearance.json`.
- Case C to `results/result_C.json` with status `infeasible` and a reason, or `not_found` if infeasibility could not be proven.

## Geometry that follows from the public boxes

These are facts about the given boxes. They are not required waypoint lists.

- Case A: the straight segment from start to goal passes through O1, so it fails obstacle clearance. `examples/sample_result_case_a.json` lists that direct segment as a rejected route.
- Case B: O1’s top is `z = 5` and the altitude cap is `4`, so a path over O1 is above the altitude cap. O2 reaches `y = 0` and `z = 9`. The open `y` gap between O2 (`y` max `2`) and O1 (`y` min `3`) is `1` m. Whether a path in that gap meets clearance `0.5` is not decided in this file.
- Case C: the wall covers the full `y` and `z` span of the bounds for `x` in `[4, 6]`. Start is at `x = 1` and goal is at `x = 9`, so every path inside the box crosses that slab. The PDF uses this situation as the example for reporting `infeasible`. The schema code for that situation is `WALL_SEPARATES_START_GOAL`. If a proof is not produced, the status is `not_found`.
