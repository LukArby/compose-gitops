#!/usr/bin/env bash
# End-to-end test of the playbooks without Docker and without a Git server:
# a local bare repository stands in for the remote (git insteadOf) and a fake
# `docker` binary reports container state. Covers: check-only run with masked diff,
# apply with healthy containers, apply with unhealthy containers (rollback), drift check.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"; rm -f "$ROOT/ansible/vars/services.yml"' EXIT
mkdir -p "$T/repos/compose" "$T/dest" "$T/bin"

git init -q -b main "$T/src"
printf 'services:\n  web:\n    image: nginx:1.27\n    environment:\n      APP_SECRET: fake-secret-123\n' > "$T/src/compose.yaml"
git -C "$T/src" add -A
git -C "$T/src" -c user.name=test -c user.email=test@example.com commit -q -m init
git clone -q --bare "$T/src" "$T/repos/compose/whoami.git"
old_file() { printf 'services:\n  web:\n    image: nginx:1.26\n    environment:\n      APP_SECRET: fake-secret-123\n' > "$T/dest/compose.yaml"; }
old_file

cat > "$T/bin/docker" <<PY
#!/usr/bin/env python3
import json, os, sys
new = "nginx:1.27" in open("$T/dest/compose.yaml").read()
bad = os.path.exists("$T/unhealthy") and new
a = sys.argv[1:]
if a[:2] == ["compose", "up"]:
    sys.exit(0)
if a[:2] == ["compose", "ps"]:
    print("c1"); sys.exit(0)
if a[0] == "inspect":
    print(json.dumps([{"Id": "c1", "Name": "/web", "RestartCount": 0,
        "State": {"Status": "running", "Health": {"Status": "unhealthy" if bad else "healthy"}},
        "HostConfig": {"RestartPolicy": {"Name": "unless-stopped"}}}]))
PY
chmod +x "$T/bin/docker"
printf '[all]\ndocker01 ansible_connection=local ansible_python_interpreter=%s\n' "$(command -v python3)" > "$T/inv.ini"
printf -- '---\ndeployments:\n  - { service: whoami, host: docker01, dest: %s/dest }\n' "$T" > "$ROOT/ansible/vars/services.yml"

# a private global git config: the redirect below must not touch the real one
export GIT_CONFIG_GLOBAL="$T/gitconfig" PATH="$T/bin:$PATH" HEALTH_STABLE=0 HEALTH_POLL=0 ANSIBLE_NOCOLOR=1
export GIT_HOST=git.example.com GIT_GROUP=compose GIT_DEPLOY_USER=user GIT_DEPLOY_TOKEN=token
git config --global url."file://$T/repos/".insteadOf "https://git.example.com/"
cd "$ROOT/ansible"
deploy() { ansible-playbook -i "$T/inv.ini" -e target_host=docker01 -e service=whoami -e ansible_become=false "$@" playbooks/deploy-compose.yml 2>&1 || true; }
fail() { echo "FAIL: $1"; echo "----- last output -----"; echo "${out:-}" | tail -40; exit 1; }

echo "1. check only: shows a masked diff and changes nothing"
out="$(deploy)"
grep -q 'CHECK ONLY' <<<"$out" || fail "no CHECK ONLY summary"
grep -q 'APP_SECRET: \*\*\*' <<<"$out" || fail "secret not masked"
! grep -q 'fake-secret-123' <<<"$out" || fail "secret printed in clear"
grep -q 'nginx:1.26' "$T/dest/compose.yaml" || fail "host file changed in check mode"

echo "2. apply with healthy containers: file updated, backup created"
out="$(deploy -e apply=true)"
grep -q 'RESULT=OK' <<<"$out" || fail "health check did not pass"
grep -q 'nginx:1.27' "$T/dest/compose.yaml" || fail "host file not updated"
ls "$T/dest"/compose.yaml.bak-* >/dev/null || fail "no backup"
[ "$(stat -c %a "$T/dest"/compose.yaml.bak-* | head -1)" = "600" ] || fail "backup is not 600"

echo "3. apply with unhealthy containers: rollback and red job"
old_file; touch "$T/unhealthy"
out="$(deploy -e apply=true)"
grep -q 'ROLLBACK_OK' <<<"$out" || fail "no rollback"
grep -q 'failed=1' <<<"$out" || fail "job not marked failed"
grep -q 'nginx:1.26' "$T/dest/compose.yaml" || fail "previous file not restored"

echo "4. drift check: reports the service as different, read-only"
out="$(ansible-playbook -i "$T/inv.ini" -e ansible_become=false playbooks/check-drift.yml 2>&1 || true)"
grep -q 'DIFFERS:compose.yaml' <<<"$out" || fail "drift not reported"
grep -q 'nginx:1.26' "$T/dest/compose.yaml" || fail "drift check changed the host"

echo "5. clone failure: the reason is shown, the credentials are not"
out="$(GIT_GROUP=missing-group GIT_DEPLOY_TOKEN=fake-token-123 deploy)"
grep -q 'git clone of https://git.example.com/missing-group/whoami.git' <<<"$out" || fail "clone failure not explained"
grep -qi 'does not appear to be a git repository\|not found\|fatal' <<<"$out" || fail "git error not shown"
! grep -q 'fake-token-123' <<<"$out" || fail "token printed"

echo "integration: ok"
