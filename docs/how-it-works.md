# How it works

![Flow](images/flow.svg)

## The pieces

| Piece | Where | What it does |
|---|---|---|
| One Git repository per service | your Git server | holds the Compose file; it is the only source of truth |
| Renovate | `renovate/` | finds new image versions and opens merge requests, following the rules in `config.js` |
| Deployment map | `ansible/vars/services.yml` | says which service runs on which host, in which directory |
| `deploy-compose.yml` | `ansible/playbooks/` | brings one service from Git to its host, checks it, rolls it back |
| `check-drift.yml` | `ansible/playbooks/` | compares every host with Git, read-only |
| A job runner | Semaphore UI, a CI job, cron, your terminal | whatever launches `ansible-playbook` |

## What a deploy does, step by step

1. Reads the entry for `service` + `target_host` from the map.
2. Clones the repository on the host with read-only credentials passed on stdin, so the token never appears in the URL, in the process list or in `.git/config`.
3. Diffs each Compose file against the one on the host and prints the diff **masked**: values of keys like `PASSWORD`, `SECRET`, `TOKEN`, `API_KEY`, passwords inside URIs and private keys become `***`.
4. Stops here unless `-e apply=true` was passed. This is the default.
5. With `apply=true`: backs up the current file next to it (mode 600, last three kept), writes the new one keeping owner and mode, and runs `docker compose up -d`.
6. Runs `compose_health.py`, which waits until every container is running and healthy (or running with no healthcheck, or a one-shot that exited 0), then checks that it stays that way and that no restart counter grows.
7. If compose fails or the check fails: puts the backup back, runs `docker compose up -d` again, checks again, and ends the job in error so it stays red.
8. Sends a notification through ntfy if `NTFY_BASE_URL` is set: plain for a deploy, highest priority for a rollback.

## Settings

All of them can be environment variables of the job or Ansible extra vars.

| Variable | Required | Meaning |
|---|---|---|
| `GIT_HOST` | yes | Git server, e.g. `git.example.com` |
| `GIT_GROUP` | yes | group or namespace holding the service repositories |
| `GIT_DEPLOY_USER`, `GIT_DEPLOY_TOKEN` | yes | read-only credentials (a deploy token) |
| `NTFY_BASE_URL` | no | ntfy server; empty means no notifications |
| `NTFY_TOKEN` | no | bearer token for ntfy |
| `NTFY_TOPIC_DEPLOY` | no | topic, default `ops-deploy` |

Health check timing: `health_timeout` per service in the map (default 180 s), plus `HEALTH_STABLE` (default 15 s) and `HEALTH_POLL` (default 5 s) as environment variables on the host.

## What the rollback does not do

The rollback restores **files**, not **data**. If a database container has already migrated its data directory to the new version, starting the old image on it may fail or, worse, appear to work. This is why the Renovate rules keep databases apart, never propose a database major, and write a reminder into the merge request for images that need a manual step. Take a backup before deploying anything that migrates data.

A green health check is not a functional test either: it says the containers are up and stable, not that the application does what you need.
