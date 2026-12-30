# Documentation

Start with the root `README.md` for what the platform does and how to try the demo, and `CLAUDE.md` for how the code is organized and the rules it follows. The folders here hold what those two do not.

| Folder | What is in it |
|---|---|
| `adr/` | One decision record per decision that shaped the code. Read these before changing a boundary. |
| `contracts/` | The JSON Schema for every handoff between agents, exported from the Pydantic models. Generated: do not edit. |
| `plans/` | The plans the work was done from, with notes on what was built differently. |
| `program-management/` | The university operating model, and the ledger of every banking-era assumption and what happened to it. |

Deployment notes live beside the code they describe: `docker/docker/docker-compose.yml` for Docker, `databricks/README.md` for Databricks.

The guides that described the system before the refactor were removed in slice U12. They are in git history before that slice if you need them.
