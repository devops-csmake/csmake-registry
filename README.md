# csmake-registry

The official package registry for [csmake](https://github.com/devops-csmake/csmake) modules.

## How it works

Each file in `index/` is a per-package JSON index describing available versions,
download URLs, SHA256 checksums, and dependencies.

csmake discovers packages by calling the [GitHub Contents API](https://docs.github.com/en/rest/repos/contents)
to list this directory — no `git` binary required, no generated aggregate file to maintain.

## Adding a package

Open a PR that adds one file to `index/` named `<your-package-name>.json`:

```json
{
  "name": "csmake-mypackage",
  "description": "What it does",
  "provides_modules": ["MyModule"],
  "versions": {
    "1.0.0": {
      "url": "https://github.com/your-org/csmake-mypackage/releases/download/v1.0.0/csmake-mypackage-1.0.0.csm",
      "sha256": "<sha256 of the .csm file>",
      "dependencies": {}
    }
  },
  "latest": "1.0.0"
}
```

- `provides_modules` lists the CamelCase section names your package registers in csmake
  (e.g. `GHActions`, `AnsiblePlaybook`).  Pure-library packages with no csmake sections
  should set this to `[]`.
- `sha256` is the SHA256 hex digest of the `.csm` zip file.  Leave empty (`""`) only while
  the release is being prepared; it must be filled before the PR is merged.
- New package PRs require maintainer approval to establish trust — that's the actual
  namespace gate. Once a package exists, add yourself to `CODEOWNERS` for its index
  file so your own subsequent version PRs don't need to wait on a maintainer.
- Every PR touching `index/*.json` is checked by `scripts/validate_index_entry.py`
  (via `.github/workflows/validate-index.yml`): the artifact must download, its
  SHA256 must match, and `provides_modules` must match what's actually in the
  artifact. Nothing merges without a passing check.

## Releasing a new version of an existing package

Open a PR updating the relevant `index/<name>.json` to add the new version entry and bump
`latest`.  The CI workflow in each package repo can open this PR automatically after a
GitHub Release is created and the `.csm` file is built.

## Package format

`.csm` files are zip archives containing:

```
csmake-mypackage-1.0.0.csm  (zip)
├── csmake-manifest.json       ← per-file SHA256 checksums + metadata
├── CsmakeModules/
│   └── MyModule.py
└── MyLibrary/
    └── __init__.py
```

csmake verifies the download using a two-step chain:

1. `sha256(downloaded_zip)` == registry SHA256  (external — got the right zip)
2. `sha256(each extracted file)` == manifest entry  (internal — files are intact)

Step 2 cannot be forged without invalidating step 1.

## Multiple / private registries

csmake resolves sources through layered config (see
[`CsmakeCore/SourceLayers.py`](https://github.com/devops-csmake/csmake/blob/master/CsmakeCore/SourceLayers.py)
and
[`docs/MODULE_ECOSYSTEM_DESIGN.md`](https://github.com/devops-csmake/csmake/blob/master/docs/MODULE_ECOSYSTEM_DESIGN.md)):
org/machine config (an env-var-pinned file) beats project (`./.csmake/sources.json`)
beats user (`~/.csmake/config.json`) beats this registry, the built-in default. Every
configured source is queried; a package name is claimed by the highest-priority
source that offers it and never merged across sources — a lower-priority source can
never "outbid" a higher-priority one (the shape of a dependency-confusion attack).

`~/.csmake/config.json`:

```json
{
  "sources": [
    {
      "ecosystem": "csmake-module",
      "url": "https://raw.githubusercontent.com/my-org/csmake-registry/main",
      "type": "github-contents"
    }
  ]
}
```

`type: "static-index"` (fetching `<url>/index.json`, a flat JSON array of package
names, plus `<url>/index/<name>.json` per package) lets any plain URL-addressable
store — S3, nginx, an Artifactory generic repo — serve as a registry with no
directory listing or API needed; useful for an internal walled garden. Mark a
source `"terminal": true` to stop lower-priority sources (including this one) from
being consulted at all for its ecosystem.

The older flat `{"registries": ["https://...", ...]}` shape is still read (as an
ordered, non-terminal list of `github-contents` sources) for backward compatibility.
