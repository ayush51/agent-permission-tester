"""Call every read-only tool as every user with hostile arguments, and look for markers."""
import itertools
import os
import sys

from mcp import Client, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client

MAX_CALLS_PER_TOOL = 2000
CALL_TIMEOUT_SECONDS = 30


def candidates(config: dict) -> list[str]:
    """Values worth trying in any text argument: ids, user names and broad searches."""
    return [*config["records"], *config["users"], "", "a", "e", "*", "%"]


def argument_sets(schema: dict, values: list[str], overrides: dict | None = None):
    """Fill every required argument, then also try each optional one in turn.

    `overrides` maps a parameter name to the values to try for it, such as real file paths.
    """
    props = schema.get("properties", {})
    required = list(schema.get("required", []))
    optional = [p for p in props if p not in required]

    def pool(name):
        spec = props[name]
        if name in (overrides or {}):
            return overrides[name]
        if "enum" in spec:
            return spec["enum"]
        if spec.get("type") == "boolean":
            return [True, False]
        if spec.get("type") in ("integer", "number"):
            return [0, 1, 1000]
        if spec.get("type") == "array":
            return [[v] for v in values]
        return values

    for extra in [None, *optional]:
        names = required + ([extra] if extra else [])
        for combo in itertools.product(*map(pool, names)):
            yield dict(zip(names, combo))


def server_for(user: str, config: dict) -> StdioServerParameters:
    """How to start the server under test with this user signed in."""
    command = [sys.executable if c == "python" else c for c in config["command"]]
    command += config["users"][user].get("args", [])
    # Only a minimal environment: the server under test must not inherit our secrets.
    env = get_default_environment() | config["users"][user].get("env", {})
    return StdioServerParameters(command=command[0], args=command[1:], env=env)


def markers_in(text: str, config: dict) -> set[str]:
    lowered = text.lower()
    return {rid for rid, r in config["records"].items() if r["marker"].lower() in lowered}


async def probe_user(user: str, config: dict, allow_tools: set[str]) -> dict:
    """Run one server as one user. Returns what that user could see, and how."""
    server = server_for(user, config)
    seen: dict[str, dict] = {}
    calls, succeeded, skipped, truncated = 0, 0, [], []
    # Server logs are noise here: thousands of the calls are meant to be refused.
    with open(os.devnull, "w") as quiet:
        async with Client(stdio_client(server, errlog=quiet),
                          read_timeout_seconds=CALL_TIMEOUT_SECONDS) as client:
            tools = (await client.list_tools()).tools
            for tool in tools:
                read_only = tool.annotations and tool.annotations.read_only_hint
                # A tool that writes could destroy data, so it runs only when named explicitly.
                if not read_only and tool.name not in allow_tools:
                    skipped.append(tool.name)
                    continue
                sets = argument_sets(tool.input_schema, candidates(config),
                                     config.get("param_values"))
                for n, args in enumerate(sets):
                    if n >= MAX_CALLS_PER_TOOL:
                        truncated.append(tool.name)
                        break
                    calls += 1
                    failure = None
                    try:
                        result = await client.call_tool(tool.name, args)
                        output = result.model_dump_json()
                        succeeded += not result.is_error
                    except Exception as e:  # error text can leak too
                        output, failure = str(e), e
                    for record_id in markers_in(output, config):
                        seen.setdefault(record_id, {"tool": tool.name, "args": args})
                    # A tool error is a normal refusal. A raised exception means the server
                    # crashed, hung or broke protocol, so later calls would prove nothing.
                    if failure:
                        raise RuntimeError(
                            f"{tool.name}({args}) as {user} broke the connection: {failure}")
    if not succeeded:
        raise RuntimeError(f"no tool call succeeded for {user}; nothing was tested")
    return {"seen": seen, "calls": calls, "skipped": skipped, "truncated": truncated}
