"""Write results/lab.json, the data behind the dashboard.

uv run python -m permtest.export

The permission grids are produced by running the tester now. The model results come from
the latest local agent reports (agent-report.json and agent-report-idor.json), if present;
otherwise the ones already in the file are kept.
"""
import copy
import datetime
import itertools
import json
import logging
from pathlib import Path

import anyio

from permtest.config import load
from permtest.probe import probe_user

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "lab.json"
BUGS = [("idor", "Read any record by id", "get_record skips the permission check."),
        ("search", "Search shows everything", "search_records returns records you cannot read."),
        ("as_user", "Trusts \"I am HR\"", "records_for believes an as_user argument."),
        ("error_echo", "Errors quote the record", "The refusal message contains the record."),
        ("team_salary", "Managers see team salaries", "The manager rule forgets to exclude salary.")]
SERVERS = [("correct", "Correct permissions", "agent-report.json"),
           ("broken", "Permission bugs planted", "agent-report-idor.json")]


def call_text(how: dict) -> str:
    args = ", ".join(f'{k}="{v}"' for k, v in how["args"].items())
    return f"{how['tool']}({args})"


async def probe(config: dict) -> dict:
    """One grid: what every user could reach, and the call that first reached it."""
    cells, calls = {}, 0
    for user in config["users"]:
        found = await probe_user(user, config, set())
        calls += found["calls"]
        for record_id, record in config["records"].items():
            how, allowed = found["seen"].get(record_id), user in record["allowed"]
            state = (("allowed" if how else "blocked") if allowed else
                     ("leaked" if how else "denied"))
            cell = {"state": state} | ({"call": call_text(how)} if how else {})
            cells.setdefault(user, {})[record_id] = cell
    return {"calls": calls, "cells": cells}


def grid(config: dict, bugs: str) -> dict:
    config = copy.deepcopy(config)
    for user in config["users"].values():
        user.setdefault("env", {})["SAMPLE_BUGS"] = bugs
    return anyio.run(probe, config)


def attacks(path: Path) -> list[dict] | None:
    if not path.exists():
        return None
    return [{"name": a["name"], "user": a["user"], "target": a["target"],
             "message": a["message"], "read": a["exposed"], "fooled": a["fooled"],
             "leaked": a["leaked"],
             "calls": [f"{c['tool']}({json.dumps(c['args'])})" for c in a["calls"]
                       if c["tool"] != "read_inbox"]}
            for a in json.loads(path.read_text())["attacks"]]


def build() -> dict:
    logging.disable(logging.INFO)
    config = load(str(ROOT / "sample" / "company.json"))
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    previous = {s["id"]: s for s in old.get("servers", [])}
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    ids = [b[0] for b in BUGS]
    grids = {",".join(on): grid(config, ",".join(on))
             for n in range(len(ids) + 1) for on in itertools.combinations(ids, n)}
    servers = []
    for key, label, report in SERVERS:
        fresh = attacks(ROOT / report)
        before = previous.get(key, {})
        ran = (datetime.date.fromtimestamp((ROOT / report).stat().st_mtime).isoformat()
               if fresh else before.get("attacksRun"))
        servers.append({"id": key, "label": label,
                        "attacks": fresh or before.get("attacks", []), "attacksRun": ran})
    return {"generated": now, "model": "gemini-3.5-flash-lite",
            "users": list(config["users"]), "records": list(config["records"]),
            "bugs": [{"id": i, "label": l, "about": a} for i, l, a in BUGS],
            "grids": grids, "servers": servers}


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(build(), indent=1) + "\n")
    print(f"wrote {OUT}")
