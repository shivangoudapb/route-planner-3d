from __future__ import annotations

from nav_agent.types import ValidRoute


def _waypoint_key(wps: list) -> tuple:
    return tuple(tuple(round(c, 6) for c in p) for p in wps)


def _sort_key(preference: str):
    def key(r: ValidRoute) -> tuple:
        n_wp = len(r.waypoints)
        lex = _waypoint_key(r.waypoints)
        if preference == "clearance":
            return (-r.min_clearance_m, r.length_m, n_wp, lex)
        return (r.length_m, -r.min_clearance_m, n_wp, lex)

    return key


def assign_ranks(routes: list[ValidRoute], preference: str) -> list[ValidRoute]:
    sorted_r = sorted(routes, key=_sort_key(preference))
    result: list[ValidRoute] = []
    for idx, r in enumerate(sorted_r):
        result.append(
            ValidRoute(
                id=r.id,
                waypoints=r.waypoints,
                length_m=r.length_m,
                min_clearance_m=r.min_clearance_m,
                validation=r.validation,
                rank=idx + 1,
            )
        )
    return result