# Ansible filter `mask_secrets`: masks sensitive values in a string or a list of lines
# (compose diffs, notification bodies) BEFORE they reach the job log or a notification.
#
#   - keys with PASSWORD/SECRET/TOKEN/API_KEY/... in the name -> value replaced by ***
#   - URIs with credentials (scheme://user:password@host)    -> password replaced by ***
#   - "-----BEGIN ... PRIVATE KEY-----" blocks                -> inner lines replaced by ***
#
# Not masked: variable references (${VAR}, $VAR), paths (/run/secrets/x) and boolean
# flags (true/false/yes/no/0/1). The rest of the diff stays readable.
#
# Usage:  msg: "{{ diff_lines | mask_secrets }}"   (accepts a string or a list of strings)

import re

_KEY_RE = re.compile(
    r"""([A-Za-z0-9_.\-]*(?:PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|PRIVATE_KEY|ACCESS_KEY|CREDENTIAL)"""
    r"""[A-Za-z0-9_.\-]*["']?\s*[:=]\s*["']?)([^"'\s#,}]+)""",
    re.IGNORECASE,
)
_URI_RE = re.compile(r"([a-z][a-z0-9+.\-]*://[^/:@\s]+:)([^@\s]+)(@)", re.IGNORECASE)
_BEGIN_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
_END_KEY = re.compile(r"-----END [A-Z ]*PRIVATE KEY-----")
_NON_SECRET = {"true", "false", "yes", "no", "on", "off", "0", "1", "null", "none", "''", '""'}


def _keep(value):
    v = value.strip()
    return (not v or v.startswith("$") or v.startswith("/")
            or v.lower() in _NON_SECRET or set(v) <= {"*"})


def _mask_key(m):
    return m.group(0) if _keep(m.group(2)) else m.group(1) + "***"


def _mask_uri(m):
    return m.group(0) if _keep(m.group(2)) else m.group(1) + "***" + m.group(3)


def _mask_lines(lines):
    out, in_key = [], False
    for line in lines:
        if in_key:
            if _END_KEY.search(line):
                in_key = False
                out.append(line)
            else:
                prefix = line[:1] if line[:1] in "+- " else ""
                out.append(prefix + "***")
            continue
        if _BEGIN_KEY.search(line):
            in_key = not _END_KEY.search(line)
            out.append(line)
            continue
        out.append(_URI_RE.sub(_mask_uri, _KEY_RE.sub(_mask_key, line)))
    return out


def mask_secrets(data):
    if data is None:
        return data
    if isinstance(data, (list, tuple)):
        # list of single lines (stdout_lines of a diff, for example): the state is shared
        # across lines, so multi-line private key blocks are masked completely
        if all(isinstance(i, str) and "\n" not in i for i in data):
            return _mask_lines(list(data))
        return [mask_secrets(i) for i in data]
    if isinstance(data, str):
        return "\n".join(_mask_lines(data.split("\n")))
    return data


class FilterModule(object):
    def filters(self):
        return {"mask_secrets": mask_secrets}
