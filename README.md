# Plinth Registry

[简体中文](README.zh-CN.md) · [Submit an extension](CONTRIBUTING.md) · [Live index](index.json)

[Build an extension](docs/quickstart.md) · [Community registrations](plugins/)

Plinth reads [index.json](index.json), downloads ZIPs from each publisher’s GitHub Releases and checks their SHA-256 digests.

- [Plinth](https://github.com/DEEIX-AI/plinth) owns the format, project generator, checker and installer.
- [Official extensions](https://github.com/DEEIX-AI/plinth-extensions) owns first-party packages, translations and verified release records.
- Community authors host their code and ZIPs and submit one registration per package to [plugins/](plugins/).

PRs use the protected catalog’s official records. On main changes, hourly or on demand, the workflow pins one upstream release commit and verifies changed official assets and community packages. Only a successful run updates `official.rev` and `index.json` together.


```sh
PYTHONPATH=scripts python3 -m unittest discover -s tests
python3 scripts/catalog.py
python3 scripts/catalog.py --official ../plinth-extensions/releases
python3 scripts/catalog.py --sync
```

Use Python 3.11 or newer. Sync requires GitHub CLI and curl. Pass `--checker /path/to/xtask` to repeat CI checks on community ZIPs. Outputs go to `dist/`. To pause publishing, set the Actions variable `PAUSE_SYNC=true` and cancel active publication jobs. Check upstream assets and registrations before resuming.
