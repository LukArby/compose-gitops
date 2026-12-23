<p align="center">
<img src="assets/banner.svg" alt="compose-gitops: Docker Compose updates without Kubernetes, with health check and rollback" width="100%">
</p>

<p align="center">
<a href="https://github.com/LukArby/compose-gitops/actions/workflows/ci.yml"><img src="https://github.com/LukArby/compose-gitops/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<img src="https://img.shields.io/badge/license-MIT-3fb950" alt="MIT license">
<img src="https://img.shields.io/badge/Ansible-playbooks-d29922" alt="Ansible">
<img src="https://img.shields.io/badge/Renovate-self--hosted-58a6ff" alt="Renovate self-hosted">
</p>

Keep dozens of **Docker Compose stacks up to date without Kubernetes**: Renovate opens the merge requests, an Ansible playbook brings each merged change to its host, checks that the containers come back healthy and stable, and puts the previous file back if they do not.

<p align="center">
<img src="docs/images/flow.svg" alt="Flow: Renovate, merge request, Git, diff and backup, docker compose up, health check, deployed or rollback" width="100%">
</p>

## What is in the box

| Piece | What it gives you |
|---|---|
| [`ansible/playbooks/deploy-compose.yml`](ansible/playbooks/deploy-compose.yml) | Deploy of one service from Git: masked diff, backup, `docker compose up -d`, health check, rollback. **Applies nothing unless you pass `-e apply=true`.** |
| [`ansible/playbooks/check-drift.yml`](ansible/playbooks/check-drift.yml) | Read-only comparison of every host with Git |
| [`ansible/playbooks/files/compose_health.py`](ansible/playbooks/files/compose_health.py) | Health gate for a Compose project: healthy, stable, no crash loop. Standard library only |
| [`ansible/playbooks/filter_plugins/mask_secrets.py`](ansible/playbooks/filter_plugins/mask_secrets.py) | Ansible filter that masks secrets in diffs before they reach a log or a notification |
| [`renovate/config.js`](renovate/config.js) | A central Renovate configuration with the reason for every rule |
| [`docs/lessons.md`](docs/lessons.md) | The incidents behind the rules |

## Quick start

You need: Ansible on a control node, Docker Compose on the hosts, one Git repository per service with a Compose file in it, and a read-only deploy token.

```bash
git clone https://github.com/LukArby/compose-gitops.git
cd compose-gitops/ansible
cp vars/services.example.yml vars/services.yml      # map your services
cp inventories/example.ini inventories/prod.ini     # list your hosts

export GIT_HOST=git.example.com GIT_GROUP=compose
export GIT_DEPLOY_USER=deploy GIT_DEPLOY_TOKEN=...   # read-only

# 1. look, without touching anything
ansible-playbook -i inventories/prod.ini playbooks/deploy-compose.yml \
  -e target_host=docker01 -e service=whoami

# 2. apply
ansible-playbook -i inventories/prod.ini playbooks/deploy-compose.yml \
  -e target_host=docker01 -e service=whoami -e apply=true

# every host against Git, read-only
ansible-playbook -i inventories/prod.ini playbooks/check-drift.yml
```

A healthy deploy ends like this:

```
  web: running/healthy restarts=0 -> ok
RESULT=OK
APPLIED: files updated and containers healthy. Backups next to the originals (600, last 3).
```

An unhealthy one ends in error, on purpose, after putting the previous file back:

```
  web: running/unhealthy restarts=0 -> fail
RESULT=FAIL
ROLLBACK: the deploy did not come back healthy, the previous version was restored and is healthy.
```

For Renovate, copy [`renovate/`](renovate/) into a repository of its own on GitLab, list your repositories in `config.js` and schedule the pipeline. [How it works](docs/how-it-works.md) has the details and every setting.

## Three things to know before you trust it

- **The rollback restores files, not data.** If a database has already migrated to the new version, the old image may not start on it. Back up before deploying anything that migrates data; the Renovate rules here never propose a database major for that reason.
- **A green health check is not a functional test.** It says the containers are up and stable.
- **Merging does not deploy.** A merged merge request only changes Git. The deploy is a separate step you launch, or schedule once you trust it.

## Requirements and scope

- Developed with GitLab (self-hosted), Renovate on GitLab CI, Semaphore UI as the job runner and ntfy for notifications. The playbooks only need a Git server reachable over HTTPS and something that runs `ansible-playbook`; ntfy is optional.
- One Compose project per directory on the host, one repository per service (or one repository with variants in subdirectories: see `compose_path` and `src_file` in the map).
- Not a replacement for an orchestrator: no scheduling, no scaling, one host per deployment entry.

## Validating the repository

```bash
python3 -m unittest discover -s tests      # mask_secrets and compose_health
bash tests/integration.sh                  # the playbooks end to end, with a fake docker
python3 tools/make_diagrams.py             # regenerates docs/images/flow.svg and flow.drawio
```

The integration test runs the real playbooks against a local bare repository and a fake `docker` binary: check-only run, healthy apply, unhealthy apply with rollback, drift check.

The diagram has an editable source, [`docs/images/flow.drawio`](docs/images/flow.drawio), that opens in [draw.io](https://app.diagrams.net/).

## License

[MIT](LICENSE).
