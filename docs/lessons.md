# Why the rules are what they are

Each rule in `renovate/config.js` and each guard in the playbook is there because something went wrong without it.

## A PostgreSQL major is not an image bump

Merge requests proposing PostgreSQL 18 → 19 were merged on four services and deployed together. The official image does not migrate data between majors: the new container found an empty data directory for version 19 inside the volume, created it, and every stack came up with an unhealthy database. The file rollback brought the old tag back and the services recovered, because the old data directory was untouched.

Rules that came out of it: no automatic major for PostgreSQL, MySQL and MariaDB; databases always in their own merge request; patch and minor never together for a database.

## Some upgrades need a flag

A search engine jumped several minor versions and refused to start: its data needed an explicit upgrade flag in the environment. The application depending on it stayed down because of `depends_on: condition: service_healthy`.

Rule: for images known to need a manual step, `prBodyNotes` writes the step into the merge request itself, where the person merging will read it.

## Registries that do not publish a date

A "wait three days before proposing a release" rule protects from releases withdrawn after a few hours. Some registries do not expose the tag timestamp; with a strict wait those updates stay pending forever. `minimumReleaseAgeBehaviour: 'timestamp-optional'` lets them through.

## Security patches cannot wait three days

For software whose critical fixes come out together with public exploits, the three-day wait meant the merge request arrived after the upgrade had already been done by hand. Those packages are exempt from the wait, and their deploy stays manual.

## The diff is a place where secrets leak

A Compose diff printed in a job log, or sent in a notification, is the most likely place for a password in an old `environment:` block to end up in clear text. The diff is taken with `no_log`, masked once, and only the masked version is printed or sent. If the filter is missing the playbook fails instead of printing.

## A crash loop looks healthy if you look once

A container that restarts every ten seconds is "running" most of the times you look. `compose_health.py` remembers the restart counters from the first poll, fails if any of them grows, and after everything looks fine waits a stability interval and looks again.

## The token in the clone URL

`git clone https://user:token@host/...` leaves the token in `.git/config` and in the process list. The playbook passes credentials on stdin to a one-off credential helper and deletes the working directory at the end.

## The tool that updates everything must be updated carefully

Renovate updates its own image and its own pipeline template through two regex managers. Those merge requests are never grouped and always carry `needs-review`: if an update breaks Renovate, every other update stops arriving, silently.
