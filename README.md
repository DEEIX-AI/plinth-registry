# Plinth Registry

[简体中文](README.zh-CN.md) · [Submit an extension](CONTRIBUTING.md) · [Live index](index.json)

Plinth 0.1.3 still reads the [official index](https://github.com/DEEIX-AI/plinth-extensions/blob/main/index.json). The 0.1.4 preview uses this repository's [combined catalog](https://raw.githubusercontent.com/DEEIX-AI/plinth-registry/main/index.json). The desktop downloads ZIPs from the publisher's GitHub Release and checks the SHA-256 before installation.

| Repository | Responsibility |
| --- | --- |
| [plinth](https://github.com/DEEIX-AI/plinth) | Editor, native UI, manifest format and installation |
| [plinth-extensions](https://github.com/DEEIX-AI/plinth-extensions) | Official packages and releases, translations, examples, author tools and the catalog for older clients |
| **plinth-registry** | Community registrations, catalog review and the combined index |
| Author repositories | Source, licenses, issue tracking and versioned ZIPs |

The catalog groups extensions into themes, icons, templates and languages. Style overlays count as themes and panels count as templates. Markdown Callouts is approved for a future compatible stable release. It appears only after release verification and catalog sync. See [index.json](index.json) for actual listings. Platform limits come from the verified manifest. Omitting `platforms` means all desktop platforms.

## How it works

The [Catalog workflow](.github/workflows/catalog.yml) runs on main changes, hourly and on manual dispatch. It resolves the most recent official index commit, reads that exact revision, checks new or changed official packages and verifies community ZIPs. Only after a successful build can it commit [the revision](official.rev) and [the index](index.json) together. No cross-repository write token is needed.

Pull requests are checked against the recorded revision with read-only repository permissions. Python checks ZIPs in memory. For community registrations CI also builds the pinned Plinth checker and runs it on the same verified bytes in a temporary directory. To repeat this step locally, add `--checker /path/to/plinth/target/debug/xtask` to the catalog command. The checker validates all declared resources even when the package targets a different platform. The registry does not run extensions or build author source code. Plinth independently validates packages at installation.

Only approved official packages and reviewed community releases enter the catalog. Development examples and test fixtures stay local. The [offline review tests](tests/test_submission.py) create temporary registrations and in-memory ZIPs for submission, update and withdrawal.

## Local checks

Use Python 3.11 or later. Network builds use GitHub CLI (authenticated for public API reads) and curl. Run from the repository root.

```sh
PYTHONPATH=scripts python3 -m unittest discover -s tests
python3 scripts/catalog.py
python3 scripts/catalog.py --sync
python3 scripts/catalog.py --verify-all
```

The default build reads the pinned revision. Use `--sync` to preview the next automatic refresh or `--verify-all` to recheck unchanged official attachments too. Outputs go to `dist/`. The tests use a frozen [0.1.3 migration fixture](tests/fixtures/official-0.1.3.json) from [b2b0c3a](https://github.com/DEEIX-AI/plinth-extensions/commit/b2b0c3a5b827c0a88bf059f1e1a7eb3fc1c9ef77). The live catalog may advance independently.

## Recovery

A failed download, invalid history or conflicting submission stops publication. Fix the upstream release or registration and rerun Catalog. Never replace released bytes under an existing version.

For a published catalog incident, set the repository Actions variable `PAUSE_SYNC` to `true`, cancel any in-progress publish job and identify the latest verified snapshot. Restore the generated pair from that commit in a maintainer recovery commit on main, preserving the withdrawal list and excluding withdrawn IDs. Check the [index schema](schemas/index.schema.json), client parsing and downloads before resuming. Correct the underlying registrations or official source first, then clear the variable and dispatch Catalog. The old official catalog and release URLs remain independent.
