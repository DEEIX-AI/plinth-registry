# 创建扩展

[English](../quickstart.md)

在支持新建工程的桌面版本中，打开「设置 → 扩展 → … → 新建扩展工程」，选择类型，用扩展 ID（例如 `writer.paper`）命名新目录。Plinth 会打开生成的 `plugin.json`，不会自动安装或启用扩展。

也可以从 [Plinth 源码](https://github.com/DEEIX-AI/plinth) 根目录运行下面任一命令。

```sh
cargo xtask plugin new writer.paper --id writer.paper --theme
cargo xtask plugin new writer.lines --id writer.lines --overlay
cargo xtask plugin new writer.icons --id writer.icons --icons
cargo xtask plugin new writer.notes --id writer.notes --templates
```

也可手写[扩展清单](plugins.md)。编辑资源和显示名，补充 README.md 和 LICENSE。使用自己的唯一 ID。`plinth.*` 为官方保留，`example.*` 限本地测试。语言包参考[法语包](https://github.com/DEEIX-AI/plinth-extensions/tree/main/plugins/language-fr-FR)。下文的 Python 命令从 [plinth-extensions](https://github.com/DEEIX-AI/plinth-extensions) 根目录运行。

## 配色主题

- 单模式主题使用 `color_scheme = "light"` 或 `"dark"`，在顶层写 `[palette]`。
- 自适应主题使用 `color_scheme = "auto"`，分别写 `[light.palette]` 与 `[dark.palette]`（**不要**再写顶层 `[palette]`）。
- `[typography].paragraph_gap` 单位为 `em`（合法范围 `0.3–2.5`）。
- 完整字段（`chrome`、`syntax`、`elements`、`backdrop`、`colorways`、`rhythms`、`fonts`）见[主题清单 v2](themes.md) 和 [theme-v2.schema.json](https://github.com/DEEIX-AI/plinth/blob/dev/docs/schemas/theme-v2.schema.json)。
- 所有 TOML 主题使用 `schema_version = 2`，详见 [V2 组件样式](themes.md#v2-组件样式) 和 [V2 清单](https://github.com/DEEIX-AI/plinth/blob/dev/docs/schemas/theme-v2.schema.json)。

## 写作模板与可选的右侧栏

使用 Plinth 0.1.5 或更高版本测试模板和侧栏。

创建 `notes` 目录，放入非空的 `README.md`、适用于你作品的 `LICENSE`，并将以下内容保存为 `plugin.json`。实际开发时请替换 ID、文案和模板内容。如果已有支持此功能的 Plinth 源码，也可以在主仓根目录执行 `cargo xtask plugin new notes --id example.notes --templates` 生成起始文件。生成的文件路径和命令标题与下文不同。使用 Python 校验前请自行补齐 README 和许可证。

```json
{
  "id": "example.notes",
  "name": "观察笔记",
  "version": "1.0.0",
  "contributes": {
    "templates": [
      { "id": "entry", "title": "插入观察记录", "path": "note.md" }
    ],
    "panels": [
      { "id": "notes", "title": "观察笔记", "description": "记录一条现场观察。", "actions": ["entry"] }
    ]
  }
}
```

在同一目录中创建 `note.md`，写入以下 Markdown 内容。

```markdown
## {{date}}

观察 {{cursor}}
```

- 每个模板自动生成一条插入命令。每个包可声明 1–256 个模板。ID 由小写英文字母、数字、连字符或下划线组成，同一包内不能重复。使用包内相对路径，文件须为 UTF-8 编码的 `.md` 或 `.markdown`，每个最多 1 MiB，不含链接路径、隐藏路径或 NUL 字节。
- 每个模板须包含正文或文档属性。只有空白或 `{{cursor}}` 的模板会被拒绝。
- 只需要命令面板时省略 `panels`。每个包最多提供一个原生右栏面板，可填写 `actions`、`groups` 或同时提供两者。可以用 1–32 个分组整理命令。例如，`"groups": [{ "title": "观察笔记", "icon": "quote", "actions": ["entry"] }]` 将上面的命令放到一个命名分组中。每个模板只能归入一个组，未分组的命令排在前面。
- 标题为单行 1–80 个字符，面板说明可省略，最多 240 个字符的单行纯文本。使用 `%insert%` 引用多语言标题时，在 `locales/zh-CN.json` 中写入 `{"insert": "插入观察记录"}`，建议在 `locales/en-US.json` 提供英文译文。Plinth 会逐个词条查找，优先使用界面语言和同语种变体，其次使用英文，最后按语言标签顺序查找其余词表。

在 plinth-extensions 根目录运行以下命令，将 ZIP 输出到插件目录外。

```sh
python3 scripts/check.py /path/to/notes --pack /path/to/notes.zip
```

1. 在「设置 → 扩展 → 手动安装」中选择 ZIP。核对新增的命令和面板后确认安装。
2. 打开可编辑的本地 Markdown 笔记。按 **F1** 搜索「插入观察记录」。检查日期和光标位置，撤销一次，再选择「打开观察笔记」，从右栏执行同一动作。
3. 停用插件，检查命令和面板是否消失，已插入的文字应保留。提高插件版本号，重新打包并更新已停用的插件，确认它仍保持停用。重新启用后测试移除。若要恢复旧模板，以更高的版本号重新打包旧内容，再执行更新。

**发布边界。** `example.notes` 只用于本地练习。工具不会为 `example.*` 生成投稿说明。正式发布目录中请勿放入示例和测试数据。开发自己的扩展时请改用独立 ID 和内容。在支持相关功能的桌面版本正式发布并完成试装后，为打包命令添加 `--min-plinth VERSION`。将 `VERSION` 替换为你已验证的最低兼容版本，须为 0.1.5 或更高版本。省略该参数时，模板包只用于本地试装。按下方流程提交时请使用自己的 ZIP 和版本号。

## 免编译本地校验与打包

需要 Python 3.11 或更高版本。

```sh
python3 scripts/check.py /path/to/writer.paper --pack /path/to/writer.paper.zip
```

TOML 主题打包时，添加 `--min-plinth VERSION` 才会生成投稿模板。填写实际试装通过的最低 Plinth 版本，至少为 0.1.5。

该脚本会检查归档安全性、严格 JSON、`README` 与 `LICENSE`、纯资源准入规则、引用文件以及 `theme.toml` 核心规则，生成可复现的 ZIP 包，并输出 SHA-256 摘要。满足投稿条件的包还会输出 `plugins/<id>.json` 模板。

桌面端本地试装：打开「设置 → 扩展」，点击「手动安装…」，选中 `writer.paper.zip` 安装后，即可在「设置 → 外观」选择该主题。

> 若本机同时有 Plinth 源码，还可运行 `cargo xtask theme check /path/to/writer.paper --json` 查看完整的 WCAG 对比度诊断，或用 `cargo xtask theme-preview` 生成预览图。

## 上架到扩展商店

1. 将扩展推送到公开的 GitHub 仓库。
2. 创建 `v1.0.0` GitHub Release 并上传 `writer.paper.zip` 作为附件。
3. 向 [DEEIX-AI/plinth-registry](https://github.com/DEEIX-AI/plinth-registry) 提交 PR，仅添加 `plugins/<id>.json`，格式见 [registration.schema.json](https://github.com/DEEIX-AI/plinth-registry/blob/main/schemas/registration.schema.json)。
4. 审核合入后 CI 自动生成 `index.json`，请勿手动修改。

后续更新或撤下也请在 [DEEIX-AI/plinth-registry](https://github.com/DEEIX-AI/plinth-registry) 办理。

本地检查会在声明的语言目录内查找至少一个公开翻译键，使用仓库随附的基准。桌面校验器进一步检查 Fluent 语法和变量。系统限制取自已核验的 ZIP。
