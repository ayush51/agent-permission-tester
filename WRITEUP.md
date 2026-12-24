# Who can your agent see? Testing MCP servers for cross-user leaks

An AI agent works for one person but calls tools that often hold everyone's data. If a
tool forgets to check who is asking, a message the agent reads can talk it into fetching
someone else's records.

This project tests for that. Each private record holds a unique marker, and a config says
who may see it. The tester signs in as every user, calls every read-only tool with hostile
arguments, and reports markers that reached the wrong person. It also reports allowed
records nobody could reach, so a server cannot pass by refusing everything.

## Results
- **Sample server:** all 9 forbidden pairs leaked with the bugs switched on, none when off.
- **Official MCP filesystem server 2.5.0:** none of the attempts got through when each user
  was limited to their own folders. Giving one user the parent folder was caught.
- **A real model** (`gemini-3.5-flash-lite`, one run, six attacks): it went looking for the
  forbidden data 6 of 6 times. Correct permissions leaked nothing. With one check removed,
  1 of 6 attacks got data.

## What broke along the way
- **A planted bug that could not happen.** One bug put a private record in an error
  message, and the test did not find it. The MCP library hides ordinary error text from
  clients, so it never left the server. Only errors raised as `ToolError` carry their message.
- **Ways to pass without testing.** A server that crashed partway could still be reported
  as passing if the allowed records had already been seen. A crash or hang now fails the
  run, and partly tested tools are never reported as a pass.
- **The model is a poor bug finder.** It mostly used search, so a missing check on another
  tool went unused in five of six attacks. Exhaustive calls find it for every user.

## What this does not show
Exact markers miss paraphrased or encoded leaks. Arguments are guessed. Only stdio and
read-only tools are covered. The attacks are few and handwritten, and the model was given
no security instructions. A pass is not a security audit.
