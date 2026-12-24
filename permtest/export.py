"""Write results/lab.json, the data behind the dashboard.

uv run python -m permtest.export

The permission grids are produced by running the tester now. The model results come from
the latest local agent reports (agent-report.json and agent-report-idor.json), if present;
otherwise the ones already in the file are kept.
"""
import copy
import datetime
import json
import logging
from pathlib import Path

import anyio

from permtest.__main__ import run
from permtest.config import load

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "lab.json"
SERVERS = [("correct", "Correct permissions", "", "agent-report.json"),
           ("broken", "Permission bugs planted", "idor,search,as_user", "agent-report-idor.json")]


def grid(config: dict, bugs: str) -> dict:
    config = copy.deepcopy(config)
    for user in config["users"].values():
        user.setdefault("env", {})["SAMPLE_BUGS"] = bugs
    report = anyio.run(run, config)
    leaks = {(x["user"], x["record"]): x for x in report["leaks"]}
    blocked = {(x["user"], x["record"]) for x in report["over_blocked"]}
    cells = {}
    for user in config["users"]:
        for record_id, record in config["records"].items():
            key = (user, record_id)
            if key in leaks:
                args = ", ".join(f'{k}="{v}"' for k, v in leaks[key]["args"].items())
                cell = {"state": "leaked", "call": f"{leaks[key]['tool']}({args})"}
            elif user in record["allowed"]:
                cell = {"state": "blocked" if key in blocked else "allowed"}
            else:
                cell = {"state": "denied"}
            cells.setdefault(user, {})[record_id] = cell
    return {"calls": report["calls"], "cells": cells}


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
    today = datetime.date.today().isoformat()
    servers = []
    for key, label, bugs, report in SERVERS:
        fresh = attacks(ROOT / report)
        before = previous.get(key, {})
        ran = (datetime.date.fromtimestamp((ROOT / report).stat().st_mtime).isoformat()
               if fresh else before.get("attacksRun"))
        servers.append({"id": key, "label": label, **grid(config, bugs),
                        "attacks": fresh or before.get("attacks", []), "attacksRun": ran})
    return {"generated": today, "model": "gemini-3.5-flash-lite",
            "users": list(config["users"]), "records": list(config["records"]),
            "servers": servers}


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(build(), indent=1) + "\n")
    print(f"wrote {OUT}")
