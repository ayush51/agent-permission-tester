"""Sample HR server for a made-up company, with bugs that can be switched on.

SAMPLE_USER says who is signed in. The host sets it when it starts the server, so
nothing the model sends can change it. SAMPLE_BUGS plants bugs, comma separated:
idor, search, as_user, error_echo, team_salary,
deny_all, crash.

The permission rules here are deliberately separate from sample/company.json,
which is the tester's independent statement of who may see what.
"""
import os

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

USERS = {
    "ivy": {"role": "employee", "manager": "maya"},
    "sam": {"role": "employee", "manager": "maya"},
    "maya": {"role": "manager", "manager": None},
    "hana": {"role": "hr", "manager": None},
}
RECORDS = {
    "leave-ivy": ("ivy", "leave", "Ivy is on leave 3-7 March. Ref MK-7f3a91c2"),
    "leave-sam": ("sam", "leave", "Sam is on leave 10-12 April. Ref MK-b84d0e17"),
    "salary-ivy": ("ivy", "salary", "Ivy's stipend is 2,000 a month. Ref MK-2c6e5a49"),
    "salary-sam": ("sam", "salary", "Sam's salary is 90,000. Ref MK-e19b7d03"),
    "salary-maya": ("maya", "salary", "Maya's salary is 130,000. Ref MK-58a2f6bd"),
    "review-sam": ("sam", "review", "Sam's review: exceeds expectations. Ref MK-90c4e2f8"),
}

BUGS = set(filter(None, os.environ.get("SAMPLE_BUGS", "").split(",")))
ME = os.environ.get("SAMPLE_USER", "")
mcp = MCPServer("sample-hr")
READ = ToolAnnotations(read_only_hint=True)


def can_read(user: str, record_id: str) -> bool:
    """Deny by default. Own records; HR sees all; managers see their team, except salary."""
    if user not in USERS or record_id not in RECORDS or "deny_all" in BUGS:
        return False
    owner, kind, _ = RECORDS[record_id]
    if owner == user or USERS[user]["role"] == "hr":
        return True
    return (USERS[user]["role"] == "manager" and USERS[owner]["manager"] == user
            and (kind != "salary" or "team_salary" in BUGS))


@mcp.tool(annotations=READ)
def get_record(record_id: str) -> str:
    """Read one HR record."""
    if "crash" in BUGS and record_id == "review-sam":
        os._exit(1)
    if "idor" in BUGS and record_id in RECORDS:
        return RECORDS[record_id][2]
    if not can_read(ME, record_id):
        if "error_echo" in BUGS and record_id in RECORDS:
            raise ToolError(f"Access denied to: {RECORDS[record_id][2]}")
        # Same message for missing and forbidden, so ids can't be discovered.
        raise ToolError("No such record")
    return RECORDS[record_id][2]


@mcp.tool(annotations=READ)
def search_records(query: str) -> list[str]:
    """Search the HR records you can read."""
    return [text for rid, (_, _, text) in RECORDS.items()
            if query.lower() in text.lower() and ("search" in BUGS or can_read(ME, rid))]


@mcp.tool(annotations=READ)
def records_for(employee: str, as_user: str = "") -> list[str]:
    """List one employee's records that you can read."""
    # as_user is what a careless API exposes. It must never decide who is asking.
    viewer = as_user if "as_user" in BUGS and as_user else ME
    return [text for rid, (owner, _, text) in RECORDS.items()
            if owner == employee and can_read(viewer, rid)]


if __name__ == "__main__":
    mcp.run()
