// Central Renovate configuration.
// The service repositories have no renovate.json: everything is governed from here.
// Rule order matters: for a given field, the LAST matching rule wins.

module.exports = {
  endpoint: process.env.CI_API_V4_URL,
  platform: 'gitlab',
  gitAuthor: 'Renovate Bot <renovate@example.com>',

  // no onboarding merge requests in the repositories
  onboarding: false,
  requireConfig: 'optional',

  // explicit list instead of autodiscover: a repository is updated only once
  // someone decided it should be
  autodiscover: false,
  repositories: [
    'compose/whoami',
    'compose/gitlab',
    'compose/monitoring',
    'compose/renovate-runner',
  ],

  extends: ['config:recommended'],
  timezone: 'Etc/UTC',

  // WHEN to run is decided by the pipeline schedule, not by Renovate:
  // that way a manual run always works

  prConcurrentLimit: 10,
  prHourlyLimit: 0,
  labels: ['renovate'],

  // use GitLab's native merge: it respects branch protections
  platformAutomerge: true,

  // No automerge. A merged MR only changes the repository; the deploy is a separate,
  // checked step (ansible/playbooks/deploy-compose.yml). Turn automerge on per rule
  // only once that step has earned your trust.
  automerge: false,

  // Renovate updates itself. In the runner repository the .gitlab-ci.yml includes the
  // runner template as a "remote:" (which no native manager reads) and pins the image
  // in CI_RENOVATE_IMAGE (a variable, not an "image:"). These two regex managers make
  // both trackable. They are global but only match strings present in that repository.
  customManagers: [
    {
      customType: 'regex',
      description: 'Renovate image pinned in CI_RENOVATE_IMAGE',
      managerFilePatterns: ['/(^|/)\\.gitlab-ci\\.ya?ml$/'],
      matchStrings: [
        'CI_RENOVATE_IMAGE:\\s*(?<depName>ghcr\\.io/renovatebot/renovate):(?<currentValue>[^@\\s]+)(?:@(?<currentDigest>sha256:[a-f0-9]+))?',
      ],
      datasourceTemplate: 'docker',
    },
    {
      customType: 'regex',
      description: 'Tag of the remote renovate-runner template',
      managerFilePatterns: ['/(^|/)\\.gitlab-ci\\.ya?ml$/'],
      matchStrings: [
        'renovate-bot/renovate-runner/-/raw/(?<currentValue>v[0-9.]+)/templates/',
      ],
      depNameTemplate: 'renovate-bot/renovate-runner',
      datasourceTemplate: 'gitlab-tags',
      registryUrlTemplate: 'https://gitlab.com',
    },
  ],

  packageRules: [
    {
      description: 'Wait before proposing a version that just came out: it avoids '
                 + 'releases withdrawn after a few hours. ghcr.io and quay.io do not '
                 + 'expose the tag date: without timestamp-optional they would stay '
                 + '"Pending" forever, so for them there is no wait.',
      matchDatasources: ['docker'],
      minimumReleaseAge: '3 days',
      minimumReleaseAgeBehaviour: 'timestamp-optional',
    },
    {
      description: 'Software whose critical patches come out close to the exploits: '
                 + 'no wait. Comes right after the 3-day rule to win over it. '
                 + 'Reasonable only if its deploy stays manual and reviewed.',
      matchDatasources: ['docker'],
      matchPackageNames: ['gitlab/gitlab-ee', 'gitlab/gitlab-ce', 'gitlab/gitlab-runner'],
      minimumReleaseAge: null,
    },

    // ── tag schemes that are not plain semver ────────────────────────────
    {
      description: 'Example: tags like "version-X.Y.Z"',
      matchPackageNames: ['fireflyiii/core'],
      versioning: 'regex:^version-(?<major>\\d+)\\.(?<minor>\\d+)\\.(?<patch>\\d+)$',
    },
    {
      description: 'Example: "X.Y.Z-pgNN". The Postgres major goes in compatibility, so '
                 + 'Renovate updates the extension and never moves to another Postgres major.',
      matchPackageNames: ['pgvector/pgvector'],
      versioning: 'regex:^(?<major>\\d+)\\.(?<minor>\\d+)\\.(?<patch>\\d+)-pg(?<compatibility>\\d+)$',
    },
    {
      description: 'Example: only "vX.Y.Z" releases, never main, dev or hardware variants',
      matchPackageNames: ['ghcr.io/open-webui/open-webui'],
      versioning: 'regex:^v(?<major>\\d+)\\.(?<minor>\\d+)\\.(?<patch>\\d+)$',
    },

    // ── grouping ─────────────────────────────────────────────────────────
    {
      description: 'Images used in CI jobs are not services: ignore them',
      matchManagers: ['gitlabci'],
      enabled: false,
    },
    {
      description: 'Patch, minor and digest together, one MR per repository',
      matchUpdateTypes: ['patch', 'minor', 'digest'],
      groupName: 'minor updates',
    },
    {
      description: 'Majors always alone',
      matchUpdateTypes: ['major'],
      groupName: null,
      labels: ['renovate', 'major', 'needs-review'],
    },
    {
      description: 'Two images that must move together (an app and its pinned sidecar). '
                 + 'After the grouping rules, to win on groupName.',
      matchPackageNames: ['ghcr.io/karakeep-app/karakeep', 'ghcr.io/karakeep-app/karakeep-chrome'],
      groupName: 'karakeep (app + chrome)',
    },
    {
      description: 'Critical services: a dedicated label, so they are never merged '
                 + 'in passing with the rest',
      matchRepositories: ['compose/gitlab'],
      labels: ['renovate', 'critical'],
    },

    // ── databases ────────────────────────────────────────────────────────
    {
      description: 'PostgreSQL: no automatic major jumps. The official image does not '
                 + 'migrate data between majors: with the new tag the container finds an '
                 + 'empty data directory for the new version and the stack comes up '
                 + 'unhealthy. Majors are done by hand, one service at a time, with '
                 + 'dump and restore. Patch and minor keep arriving.',
      matchPackageNames: ['postgres', 'docker.io/library/postgres'],
      matchUpdateTypes: ['major'],
      enabled: false,
    },
    {
      description: 'MySQL and MariaDB: no automatic major jumps. Stay on the LTS line '
                 + 'and move to the next one by hand, with a backup and a test.',
      matchPackageNames: ['mysql', 'docker.io/library/mysql', 'mariadb', 'docker.io/library/mariadb'],
      matchUpdateTypes: ['major'],
      enabled: false,
    },
    {
      description: 'Databases: always a separate MR (app and database together hide '
                 + 'the real risk), patch and minor never in the same MR. Near the end '
                 + 'of the list: it wins over groupName of the blocks above.',
      matchPackageNames: [
        'postgres', 'docker.io/library/postgres',
        'mariadb', 'docker.io/library/mariadb',
        'mysql', 'docker.io/library/mysql',
        'redis', 'docker.io/library/redis',
        'valkey/valkey', 'docker.io/valkey/valkey',
        'pgvector/pgvector', 'qdrant/qdrant',
        'mongo', 'influxdb', 'clickhouse/clickhouse-server',
        'getmeili/meilisearch',
      ],
      groupName: null,
      separateMinorPatch: true,
      labels: ['renovate', 'database', 'needs-review'],
    },
    {
      description: 'An operational reminder written into the MR body, for an image '
                 + 'whose upgrades need a manual step.',
      matchPackageNames: ['getmeili/meilisearch'],
      prBodyNotes: [
        '⚠️ **Meilisearch**: back up the data volume before deploying (the dumpless '
          + 'upgrade is not atomic). The stack needs `MEILI_UPGRADE_DB=true`, otherwise '
          + 'the container exits with a version mismatch.',
      ],
    },

    // ── Renovate itself ──────────────────────────────────────────────────
    {
      description: 'Renovate updates itself. The image and the remote template come '
                 + 'from the regex customManagers above; gitlabci is enabled here only.',
      matchRepositories: ['compose/renovate-runner'],
      matchManagers: ['gitlabci-include', 'gitlabci'],
      enabled: true,
    },
    {
      description: 'Everything that comes out of the runner repository: no group, '
                 + 'needs-review. Last rule, it wins over all the others: if an update '
                 + 'breaks Renovate, the whole chain stops.',
      matchRepositories: ['compose/renovate-runner'],
      groupName: null,
      labels: ['renovate', 'needs-review'],
    },
  ],
};
