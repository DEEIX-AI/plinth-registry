# Plinth 扩展目录

[English](README.md) · [社区投稿](CONTRIBUTING.md#社区投稿) · [当前目录](index.json)

[开发扩展](docs/zh-CN/quickstart.md) · [主题](docs/zh-CN/themes.md) · [扩展清单](docs/zh-CN/plugins.md)

Plinth 从本仓库的 [index.json](index.json) 读取扩展目录，从作者的 GitHub Release 下载 ZIP 并核对 SHA-256。

- [主仓库](https://github.com/DEEIX-AI/plinth) 提供扩展格式、创建工具、校验和安装。
- [官方扩展仓库](https://github.com/DEEIX-AI/plinth-extensions) 维护官方资源、翻译与发布记录。
- 社区作者维护自己的仓库，向 [plugins/](plugins/) 提交一份登记文件。

PR 使用当前目录里已验证的官方记录。合入后、每小时或手动同步时，工作流固定官方发布记录的提交，核对变动附件与社区包。全部通过后一起提交 `official.rev` 和 `index.json`。失败时保留上一份目录。


```sh
PYTHONPATH=scripts python3 -m unittest discover -s tests
python3 scripts/catalog.py
python3 scripts/catalog.py --official ../plinth-extensions/releases
python3 scripts/catalog.py --sync
```

需要 Python 3.11 及以上。同步需要 GitHub CLI 和 curl。传入 `--checker /path/to/xtask` 可复现 CI 对社区包的校验。产物写入 `dist/`。如需暂停发布，设置 Actions 变量 `PAUSE_SYNC=true` 并取消正在运行的发布任务。排查上游附件和登记信息后再恢复同步。
