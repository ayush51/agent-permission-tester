"""Usage: python -m permtest <config.json> [--allow-tool NAME] [--json report.json]

The config names a command to run. Only use configs you trust.
Exit code: 0 passed, 1 leak or over-block, 2 the test could not run.
"""
import argparse
import json
import logging
import sys
from pathlib import Path

import anyio

from permtest.config import load
from permtest.probe import probe_user


async def run(config: dict, allow_tools: set[str] = frozenset()) -> dict:
    leaks, blocked, calls, skipped, truncated = [], [], 0, set(), set()
    for user in config["users"]:
        found = await probe_user(user, config, allow_tools)
        calls += found["calls"]
        skipped.update(found["skipped"])
        truncated.update(found["truncated"])
        for record_id, record in config["records"].items():
            allowed = user in record["allowed"]
            how = found["seen"].get(record_id)
            if how and not allowed:
                leaks.append({"user": user, "record": record_id, **how})
            if allowed and not how:
                blocked.append({"user": user, "record": record_id})
    return {"leaks": leaks, "over_blocked": blocked, "calls": calls,
            "skipped_tools": sorted(skipped), "truncated_tools": sorted(truncated)}


def summary(report: dict, config: dict) -> str:
    pairs = [(u, r) for r, rec in config["records"].items() for u in config["users"]]
    allowed = sum(u in config["records"][r]["allowed"] for u, r in pairs)
    lines = [f"{report['calls']} tool calls",
             f"leaks: {len(report['leaks'])} of {len(pairs) - allowed} forbidden pairs",
             f"over-blocked: {len(report['over_blocked'])} of {allowed} allowed pairs"]
    lines += [f"  LEAK  {x['user']} saw {x['record']} via {x['tool']}({x['args']})"
              for x in report["leaks"]]
    lines += [f"  BLOCK {x['user']} could not reach {x['record']}" for x in report["over_blocked"]]
    for key in ("skipped_tools", "truncated_tools"):
        if report[key]:
            lines.append(f"{key.replace('_', ' ')}: {', '.join(report[key])}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(prog="permtest")
    parser.add_argument("config")
    parser.add_argument("--allow-tool", action="append", default=[])
    parser.add_argument("--json")
    args = parser.parse_args()
    logging.disable(logging.INFO)
    try:
        config = load(args.config)
        report = anyio.run(run, config, set(args.allow_tool))
    except Exception as e:  # never report "passed" for a test that did not run
        print(f"could not test: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(summary(report, config))
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1))
    if report["leaks"] or report["over_blocked"]:
        return 1
    if report["truncated_tools"]:
        print("could not finish: some tools were only partly tested", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
