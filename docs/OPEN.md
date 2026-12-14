# Open items

The assignment does not define the items below. They are not decided in [SPEC_LOCK.md](SPEC_LOCK.md) or [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md). Each one stays unresolved until a later decision during implementation. Do not fill them by assumption in code comments or docs before that decision.

## Session file

- JSON field names for the session file.
- The PDF requires keeping constraints the new request does not change, and resolving “case B” to `case_b.json` in the `--scene` directory. It does not define the file schema.

## Agent interface

- Exact tool names and JSON arguments exposed to the model.
- Prompt text.

The loop still has to match the PDF: the model chooses tools, and route generation, length, and validation stay in deterministic code. See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

## Ranking

- Lexicographic waypoint order when one waypoint list is a prefix of the other. The PDF says lexicographic waypoint order and does not define the prefix case.

## Scene id after a partial update

- `scene_id` after “Use case B obstacles and limit altitude to 4 m.” while start, goal, bounds, distance, and clearance stay from the earlier request.
- The required output path is `results/result_B.json`.
- The PDF does not say whether `scene_id` becomes `B`.

## Case B gap

- Whether the `1` m gap between O1 (`y` min `3`) and O2 (`y` max `2`) yields a valid route at clearance `0.5`.
- The validator decides this at implementation time. Do not hardcode a yes or no before that check exists.

## Provider for the four submission runs

- Which LLM provider is installed or keyed on this machine.
- Do not invent an API key.
- If none is available, the four `results/` runs wait. Tests still use the stub provider.

## Generator

- Extra generator strategies beyond the straight segment and the `+y`, `-y`, and `+z` detour families.
- Add one only if those strategies do not produce three distinct valid routes on case A.
- Do not special-case scene ids.

## Logging and process exit

- Log filename pattern beyond “one JSON line per event in `logs/`”.
- Process exit code when the result file cannot be written. The PDF only requires exit code 0 when a result file was written.

## Numeric reporting

- Rounding mode for the third decimal. The PDF says report 3 decimals and accepts `±0.01` m. It does not name a rounding mode.
