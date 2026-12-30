# Plinth 扩展目录

[English](README.md) · [社区投稿](CONTRIBUTING.md#社区投稿) · [当前目录](index.json)

Plinth 0.1.3 仍读取 [plinth-extensions 的官方目录](https://github.com/DEEIX-AI/plinth-extensions/blob/main/index.json)。0.1.4 预览改用[本仓库的汇总目录](https://raw.githubusercontent.com/DEEIX-AI/plinth-registry/main/index.json)。客户端从发布者的 GitHub Release 下载 ZIP，安装前核对 SHA-256。

| 仓库 | 职责 |
| --- | --- |
| [plinth](https://github.com/DEEIX-AI/plinth) | 编辑器、原生界面、清单规范与安装 |
| [plinth-extensions](https://github.com/DEEIX-AI/plinth-extensions) | 官方扩展、翻译、示例、打包工具、官方发布与旧版目录 |
| **plinth-registry** | 社区投稿、审核与汇总目录 |
| 作者自己的仓库 | 源码、许可、问题反馈与各版本安装包 |

[目录工作流](.github/workflows/catalog.yml)在主分支更新时、每小时及手动触发时运行。它先确定官方目录的具体提交，按该提交读取目录，核验新增或变更的官方附件，再校验社区发布包。全部成功才会一并提交 [official.rev](official.rev) 和 [index.json](index.json)。任何一项失败都保留上次成功的目录。

投稿检查使用已记录的官方版本，仅授予读取权限。Python 在内存中初检 ZIP。社区投稿还会在临时目录用固定版本的 Plinth 逐包检查同一份附件，不执行投稿内容。本地可在目录命令后加 `--checker /path/to/plinth/target/debug/xtask`。即使目标平台不同，也会校验声明的资源。安装时 Plinth 会独立校验。旧版客户端仍可从原仓获取官方目录。

目录分为主题、图标、写作模板和语言包。样式覆盖层归入主题，面板归入写作模板。Markdown Callouts 已列入官方资源名单，须等兼容的稳定版核验通过并完成目录同步后才会上架。实际条目以 [index.json](index.json) 为准。`platforms` 取自核验过的清单，省略表示支持所有桌面系统。

正式目录只收录审核通过的官方包和社区发行包。开发示例和测试包仅供本地使用。[离线审核测试](tests/test_submission.py)通过临时登记文件和内存 ZIP 演练投稿、更新与撤回。

本地测试需要 Python 3.11 或以上版本。在仓库根目录执行 `PYTHONPATH=scripts python3 -m unittest discover -s tests`。使用已登录的 GitHub CLI 和 curl 执行 `python3 scripts/catalog.py --sync` 可预览下一次同步，结果写入 `dist/`。

如需回退，先设置仓库 Actions 变量 `PAUSE_SYNC=true` 并取消进行中的发布。维护者恢复最近通过验证的目录和对应官方提交号，保留撤回记录，排除已撤回的 ID。修复来源并复核客户端读取及下载后，再恢复同步。详见[维护步骤](README.md#recovery)。
