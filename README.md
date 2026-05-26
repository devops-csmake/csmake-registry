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
- New package PRs require maintainer approval to establish trust.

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

## Multiple registries

Add private registry entries to `~/.csmake/config.json`:

```json
{
  "registries": [
    "https://raw.githubusercontent.com/my-org/csmake-registry/main",
    "https://raw.githubusercontent.com/devops-csmake/csmake-registry/main"
  ]
}
```

First match wins, enabling org-private packages without modifying this registry.
