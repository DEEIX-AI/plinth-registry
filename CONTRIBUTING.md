# Submit an extension

[中文](#社区投稿) · [Registration schema](schemas/registration.schema.json)

1. Build a declarative theme, style overlay, file icon theme, writing template package or standalone language pack. Use the [author tools and examples](https://github.com/DEEIX-AI/plinth-extensions). Keep the source, license, support and releases in your own public repository.
2. Run `python3 scripts/check.py path/to/extension --pack paper.zip` from the author tools repository. Include a non-empty root README and LICENSE except for standalone language packs. Test the ZIP in Plinth. Publish it as an immutable GitHub Release asset and record its SHA-256.
3. Submit a pull request here adding only `registry/<id>.json`. Replace all example values including the digest. Do not upload ZIPs or edit the generated catalog.

```json
{
  "id": "writer.paper",
  "version": "1.0.0",
  "repository": "OWNER/REPO",
  "tag": "v1.0.0",
  "asset": "paper.zip",
  "sha256": "REPLACE_WITH_64_LOWERCASE_HEX_DIGITS",
  "minPlinth": "0.1.3",
  "summary": {
    "en": "Warm paper theme for long-form writing.",
    "zh": "适合长文写作的暖纸主题。"
  }
}
```

Choose a unique lowercase dotted ID. The `plinth.*` namespace and the official publishing repository are reserved. The ZIP must contain a strict JSON `plugin.json` at its root with matching ID and version and no requested permissions. Use a three-part release version. Only ZIP stored or deflated files are accepted, up to 40 MiB compressed, 20 MiB unpacked, 4,096 entries and a 256 KiB manifest. Avoid links, hidden paths and duplicate filenames. Include credits and redistribution terms for bundled resources.

### Writing templates

Use the [author guide](https://github.com/DEEIX-AI/plinth-extensions/blob/main/docs/quickstart.md) to declare 1–256 Markdown templates. Each template needs text or document properties. Whitespace and `{{cursor}}` markers alone are insufficient. The optional native sidebar panel may list only distinct template IDs from the same package. Both appear in the single `templates` category. Set `minPlinth` to the earliest released version you have tested that supports these features. Plinth 0.1.3 and earlier lack support. Until a compatible release is available, test locally.

A localized label such as `%title%` needs a matching translation in a flat JSON table under `locales/`. The catalog uses one name, preferring `en-US`, then `en`, then another available translation. The app resolves labels for the current UI language.

### Publication and updates

Keep examples and test packages out of submissions. The registry rejects `example.*`, the development IDs `writer.interview` and `writer.questions`, and archives containing nested plugin manifests, other ZIPs, or `examples/` and `testdata/` directories. Reviewers should confirm the intended content and check the archive for bundled examples before merging.

For updates edit the same file, retain the repository and increase the version for changed bytes or locations. For withdrawal delete the entry and append its ID to [withdrawn.json](withdrawn.json) in the same PR. Explain the reason and confirm publisher ownership. Withdrawn IDs stay reserved. Reviewers check authorship, license, content, release metadata and installation before merging.

## 社区投稿

1. 从[官方工具与示例](https://github.com/DEEIX-AI/plinth-extensions)开始制作主题、样式覆盖层、文件图标主题、写作模板包或独立语言包。作者在自己的公开仓库维护源码、许可、反馈和发行包。
2. 在工具仓执行 `python3 scripts/check.py 扩展目录 --pack paper.zip`，在 Plinth 中试装，然后将 ZIP 发布到自己的 GitHub Release。独立语言包以外的扩展需附带非空的 README 和 LICENSE。
3. 在本仓只提交一份 `registry/<id>.json`，按上方示例替换全部字段。核对 ZIP 的 SHA-256，确保根目录 `plugin.json` 的 ID 和版本与登记一致。不要在本仓上传 ZIP 或修改生成文件。

使用小写、分段的唯一 ID，`plinth.*` 保留给官方。资源包不得申请权限。压缩包上限 40 MiB，解压后上限 20 MiB，最多 4,096 项，清单上限 256 KiB。禁止软链接、隐藏文件和重名文件。

### 写作模板

按照[作者指南](https://github.com/DEEIX-AI/plinth-extensions/blob/main/docs/zh-CN/quickstart.md)声明 1 至 256 个 Markdown 模板。每个模板须包含正文或文档属性，不能只有空白或 `{{cursor}}`。可选的原生右侧栏面板只能列出本包内的模板 ID，每个 ID 只能出现一次。模板和面板统一归入 `templates` 分类。`minPlinth` 请填写实际验证过的最低兼容发行版本。Plinth 0.1.3 及更早版本不支持该功能。兼容版本发布前，请只做本地测试。

使用 `%title%` 一类翻译引用时，请在 `locales/` 下的扁平 JSON 翻译表中提供对应文案。目录名称优先使用 `en-US`，其次是 `en`，再查找其他可用翻译。应用按当前界面语言显示标签。

### 发布和更新

请勿提交开发示例或测试包。目录拒绝 `example.*`、开发用 ID `writer.interview`、`writer.questions` 和包含嵌套插件清单、其他 ZIP、`examples/` 或 `testdata/` 目录的包。审核时还需核对包内内容，确保没有附带示例。

更新时沿用原仓库和登记文件，附件内容或地址改变时递增版本号。撤回时在同一份 PR 中删除登记并将 ID 追加到 [withdrawn.json](withdrawn.json)，说明原因并确认作者身份。撤回后保留 ID。维护者审核作者身份、许可、内容、发布信息及实际安装效果。
