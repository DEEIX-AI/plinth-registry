# Submit an extension

[中文](#社区投稿) · [Registration schema](schemas/registration.schema.json)

1. Build a declarative theme, style overlay, file icon theme or standalone language pack. Use the [author tools and examples](https://github.com/DEEIX-AI/plinth-extensions). Keep the source, license, support and releases in your own public repository.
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

For updates edit the same file, retain the repository and increase the version for changed bytes or locations. For withdrawal delete the entry and append its ID to [withdrawn.json](withdrawn.json) in the same PR. Explain the reason and confirm publisher ownership. Withdrawn IDs stay reserved. Reviewers check authorship, license, content, release metadata and installation before merging.

## 社区投稿

1. 从[官方工具与示例](https://github.com/DEEIX-AI/plinth-extensions)开始制作主题、样式覆盖层、文件图标主题或独立语言包。作者在自己的公开仓库维护源码、许可、反馈和发行包。
2. 在工具仓执行 `python3 scripts/check.py 扩展目录 --pack paper.zip`，在 Plinth 中试装，然后将 ZIP 发布到自己的 GitHub Release。独立语言包以外的扩展需附带非空的 README 和 LICENSE。
3. 在本仓只提交一份 `registry/<id>.json`，按上方示例替换全部字段。核对 ZIP 的 SHA-256，确保根目录 `plugin.json` 的 ID 和版本与登记一致。不要在本仓上传 ZIP 或修改生成文件。

使用小写、分段的唯一 ID，`plinth.*` 保留给官方。资源包不得申请权限。压缩包上限 40 MiB，解压后上限 20 MiB，最多 4,096 项，清单上限 256 KiB。禁止软链接、隐藏文件和重名文件。

更新时沿用原仓库和登记文件，附件内容或地址改变时递增版本号。撤回时在同一份 PR 中删除登记并将 ID 追加到 [withdrawn.json](withdrawn.json)，说明原因并确认作者身份。撤回后保留 ID。维护者审核作者身份、许可、内容、发布信息及实际安装效果。
