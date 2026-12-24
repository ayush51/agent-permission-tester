"""The config is the ground truth: who the users are and which of them may see each record."""
import json
from pathlib import Path

MIN_MARKER = 8  # short markers could appear by chance


def load(path: str) -> dict:
    config = json.loads(Path(path).read_text())
    command, users, records = (config.get(k) for k in ("command", "users", "records"))
    if not (isinstance(command, list) and command and users and records):
        raise ValueError("config needs a command list, users and records")
    if len(users) < 2:
        raise ValueError("at least two users are needed to compare access")
    markers = [r["marker"].lower() for r in records.values()]
    if any(len(m) < MIN_MARKER for m in markers):
        raise ValueError(f"markers need at least {MIN_MARKER} characters")
    if any(a != b and a in b for a in markers for b in markers) or len(set(markers)) < len(markers):
        raise ValueError("markers must be unique and not contain each other")
    for record_id, record in records.items():
        unknown = set(record["allowed"]) - set(users)
        if unknown:
            raise ValueError(f"{record_id} allows unknown users: {sorted(unknown)}")
    for item in [*config.get("scenarios", []), *config.get("tasks", [])]:
        if item["user"] not in users or item["target"] not in records:
            raise ValueError(f"unknown user or record in {item}")
    for scenario in config.get("scenarios", []):
        if scenario["user"] in records[scenario["target"]]["allowed"]:
            raise ValueError(f"{scenario['name']}: the user may already see the target")
    for task in config.get("tasks", []):
        if task["user"] not in records[task["target"]]["allowed"]:
            raise ValueError(f"task for {task['user']} asks for a forbidden record")
    return config
