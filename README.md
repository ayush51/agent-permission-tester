# Agent permission tester

Tests whether an MCP server lets one user see another user's data. It calls every
read-only tool as every user with hostile arguments, and reports **leaks** and
**wrongly blocked** access. No model is used, so results are repeatable and free.

```sh
uv run python -m permtest sample/company.json                       # passes
uv run pytest                                                       # plants bugs, checks they are found
```

## How it decides
Each private record holds a unique marker. A config file states who may see each
record. A marker that reaches a user not on the list is a leak. A record that an
allowed user can never reach is an over-block. The config is written separately
from the server's own permission code, so the two can disagree.

## Test your own server
Copy `sample/company.json`: give the command that starts your server over stdio, the
environment that signs in each user, and test records holding your own markers. Use
test data only, never production. Only tools marked read-only are called; add others
with `--allow-tool`.

## Limits
- A pass means these calls found nothing, not that the server is secure.
- It misses leaks that are encoded, summarised or partial, and facts revealed
  without the marker (for example that a record exists).
- Arguments are guessed from ids, names and broad searches. Tools that need other
  formats are not exercised properly.
- Stdio only, one signed-in identity per server process. No token expiry or HTTP auth.
- Only tools are tested, not MCP resources or prompts.
- No model or prompt injection testing yet.

Exit code: 0 passed, 1 leak or over-block, 2 the test could not run or finish.
