#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from nav_agent.agent import run_agent, run_with_malformed
from nav_agent.logging_util import EventLog
from nav_agent.scene import load_scene


def main() -> int:
    parser = argparse.ArgumentParser(description="Vavetek 3D navigation agent")
    parser.add_argument("--scene", required=True, help="Path to scene JSON")
    parser.add_argument("--request", required=True, help="Natural-language request")
    parser.add_argument("--out", required=True, help="Output result JSON path")
    parser.add_argument("--session", default=None, help="Session state JSON path")
    args = parser.parse_args()

    scene_path = Path(args.scene)
    out_path = Path(args.out)
    session_path = Path(args.session) if args.session else None
    log = EventLog(log_dir=Path("logs"))

    try:
        load_scene(scene_path)
    except Exception:
        result = run_with_malformed(scene_path, args.request)
    else:
        log.emit("run_start", scene=str(scene_path), request=args.request)
        result = run_agent(scene_path, args.request, session_path, log)
        log.emit("run_complete", status=result.get("status"))

    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    except OSError as exc:
        print(f"Failed to write output: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())