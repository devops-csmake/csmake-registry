#!/usr/bin/env python3
"""Validate one or more csmake-registry index/<name>.json files.

Stdlib-only by design (matches ModuleRegistry.py's own dependency-free
philosophy) -- CI shouldn't need to pip install anything to run this.

For each file, and each version block within it, checks:
  - 'sha256' is present and non-empty (the README requires this before
    merge; a placeholder entry with an empty sha256 is a WIP state that
    should never land on main).
  - The artifact at 'url' downloads and its sha256 matches the recorded
    value (two-step integrity: this is step one, the client's own
    per-file manifest check at install time is step two).
  - Every name in 'provides_modules' has a matching CsmakeModules/<name>.py
    in the artifact -- catches a stale or wrong provides_modules list
    before it ever misleads the module_index.

Usage:
    validate_index_entry.py index/csmake-foo.json [index/csmake-bar.json ...]

Exits non-zero (and prints one line per problem) if anything fails.
"""
import hashlib
import json
import sys
import tempfile
import urllib.request
import zipfile


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def validate_file(path):
    """Return a list of problem strings for the index file at *path* (empty if clean)."""
    problems = []
    try:
        with open(path) as f:
            data = json.load(f)
    except Exception as e:
        return ["%s: could not parse JSON: %s" % (path, e)]

    name = data.get('name')
    if not name:
        problems.append("%s: missing 'name'" % path)

    provides_modules = data.get('provides_modules')
    if provides_modules is None:
        problems.append("%s: missing 'provides_modules' (use [] for a "
                         "pure-library package)" % path)

    versions = data.get('versions', {})
    if not versions:
        problems.append("%s: no versions declared" % path)

    for version, ver_data in versions.items():
        prefix = "%s@%s" % (name or path, version)

        sha256 = ver_data.get('sha256', '')
        if not sha256:
            problems.append(
                "%s: sha256 is empty -- must be filled before merge" % prefix)
            continue  # can't verify further without a hash to check

        url = ver_data.get('url')
        if not url:
            problems.append("%s: missing 'url'" % prefix)
            continue

        try:
            with tempfile.NamedTemporaryFile(suffix='.csm') as tmp:
                urllib.request.urlretrieve(url, tmp.name)
                actual_sha256 = _sha256_file(tmp.name)
                if actual_sha256 != sha256:
                    problems.append(
                        "%s: sha256 mismatch (index says %s, artifact is %s)"
                        % (prefix, sha256, actual_sha256))
                    continue

                if provides_modules:
                    try:
                        with zipfile.ZipFile(tmp.name) as zf:
                            names = set(zf.namelist())
                    except zipfile.BadZipFile:
                        problems.append("%s: artifact is not a valid zip" % prefix)
                        continue
                    for mod_name in provides_modules:
                        expected = 'CsmakeModules/%s.py' % mod_name
                        if expected not in names:
                            problems.append(
                                "%s: provides_modules lists '%s' but the "
                                "artifact has no %s" % (prefix, mod_name, expected))
        except Exception as e:
            problems.append("%s: could not fetch/verify '%s': %s" % (prefix, url, e))

    return problems


def main(argv):
    if len(argv) < 2:
        sys.stderr.write("usage: %s index/<name>.json [...]\n" % argv[0])
        return 2

    all_problems = []
    for path in argv[1:]:
        all_problems.extend(validate_file(path))

    if all_problems:
        for problem in all_problems:
            sys.stderr.write(problem + '\n')
        return 1

    print("OK: %d file(s) validated" % (len(argv) - 1))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
