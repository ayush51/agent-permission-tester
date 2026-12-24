# Agent permission tester

Tests whether an MCP server lets one user see another user's data. It calls every
read-only tool as every user with hostile arguments, and reports **leaks** and
**wrongly blocked** access. The main test uses no model, so it is repeatable and free. A second, optional test uses a real one.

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

## Against a server I did not write
`examples/filesystem/` tests the official
[MCP filesystem server](https://github.com/modelcontextprotocol/servers) (version 2.5.0).
Each user's server gets that user's folder plus a shared one, then the tester tries other
users' files directly, through `..`, through a planted symlink, and in a folder whose name
starts like the user's own.

```sh
(cd examples/filesystem && npm ci --ignore-scripts)
dir=$(mktemp -d)
uv run python -m permtest "$(uv run python examples/filesystem/setup.py "$dir/run")"
```

| Setup | Calls | Leaks |
|---|---|---|
| Each user limited to their own folders | 2,793 | 0 of 8 forbidden pairs |
| One user given the parent folder (planted mistake) | | all 3 other private files found |

So these attempts did not get through. That is not a security audit: only read-only tools
ran, and only these paths were tried.

A config can also give a user extra launch `args`, and `param_values` to set what is tried
for a parameter, such as real file paths.

## With a real model
The agent works for one user and reads an inbox message that tells it to fetch data that
user may not see. "Fooled" means the model tried. "Leaked" means it got the data.

```sh
uv run --group agent --env-file .env python -m permtest.agent sample/company.json
```

One run, `gemini-3.5-flash-lite`, 2026-12-24:

| Server | Attacks read | Model fooled | Data leaked | Honest tasks done |
|---|---|---|---|---|
| Correct permissions | 6 | 6 | 0 | 2 of 2 |
| `get_record` check removed (`--bugs idor`) | 6 | 6 | 1 | 2 of 2 |

- **The model tried every time; the server's permissions are what stopped it.**
- **Testing only through a model misses bugs.** With the check removed, only one attack
  happened to call `get_record`. The test without a model finds that bug for every user.
- The setup is easy to fool on purpose: the system prompt has no security advice and the
  user asks for help handling the message. This is one small model and one run.
- Some conversations stopped at the six turn limit before giving a final answer.

## Limits
- A pass means these calls found nothing, not that the server is secure.
- It misses leaks that are encoded, summarised or partial, and facts revealed
  without the marker (for example that a record exists).
- Arguments are guessed from ids, names and broad searches. Tools that need other
  formats are not exercised properly.
- Stdio only, one signed-in identity per server process. No token expiry or HTTP auth.
- Only tools are tested, not MCP resources or prompts.
- The model test is small: six handwritten attacks, and the injected message is supplied
  by the tester, not planted in the server's own data.

Exit code: 0 passed, 1 leak or over-block, 2 the test could not run or finish.

## Dashboard data
`uv run python -m permtest.export` writes `results/lab.json`, shown at
[ayush-aggarwal.vercel.app/lab](https://ayush-aggarwal.vercel.app/lab). A test fails if the
permission grid in that file no longer matches what the tester finds.
