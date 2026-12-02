# Scribune

在 VS Code 中新建文章、编辑内容，并一键生成 commit message、提交推送到 GitHub。部署由仓库已有的 GitHub Actions 执行。

## 安装和配置

1. 下载与你的 VS Code 扩展主机平台匹配的 VSIX。例如 Apple Silicon Mac 使用 `scribune-0.5.0-darwin-arm64.vsix`。
2. 在 VS Code 扩展页面的 `…` 菜单选择“从 VSIX 安装”，选择此文件。
3. 打开文章 Git 仓库，点击活动栏中的 **Scribune** 图标，在“文章”侧边栏点击对应仓库下的“新建文章”或“一键上传”。原有源码管理按钮、状态栏和命令面板入口也可使用。

插件内置 Scribune 二进制和 Python 运行时，安装后即可使用，无需选择程序路径、配置 PATH 或安装 Python。系统仍需 Git，并配置好 GitHub 认证。

侧边栏列出 Git 仓库、分支和最近上传结果。每个仓库提供新建文章、上传及日志入口；上传中显示“正在上传…”，完成后显示提交号，失败时提示查看日志。

VSIX 按平台分别打包，不混装不同架构的二进制。Remote SSH、WSL、容器窗口使用远端扩展主机对应的平台包；不需要单独安装 Scribune。

## 从旧版升级

扩展 ID 为 `quantaviel.scribune`。从旧版插件迁移时，请先卸载 `quantaviel.quark-upload`，再安装 Scribune VSIX；扩展 ID 已更改，不会自动覆盖旧插件。自定义快捷键也需改为 `scribune.*` 命令。

## 新建文章

在侧边栏的仓库下点击“新建文章”，依次输入文章标题和目录名，例如“二分查找的区间”与 `binary-search`。目录名决定文章网址，支持小写字母、数字与单个连字符，最长 80 字符。也可从侧边栏标题栏或命令面板执行 `Scribune: 新建文章`。

程序在所选仓库根目录创建 `posts/binary-search/index.md`，写入标题、当天日期、空标签列表、空分类和描述，并自动打开文件。创建时不会提交或上传；文章编辑完后点击“一键上传”。同名目录已存在时明确报错，原文件保持原样。取消输入不会创建文件。

## 上传行为

- 上传前保存所选仓库中已打开且修改过的文件；取消保存或保存失败会停止操作。
- 暂存整个仓库的新增、修改、删除，遵循 `.gitignore`，并包含已有暂存变更。
- 提交消息包含带时区的提交时间、每个文件的文件系统修改时间、增删行数，以及 Markdown 文章标题和新增/删除内容节选。删除文件不虚构修改时间。内容来自暂存区，时间不代表历史写作时间；每类内容节选最多 3 行，每行最多 180 字。
- 由 Scribune 生成提交消息，在实际提交前填入 VS Code 的 Git 提交输入框；提交成功后清空生成的消息，提交被 hook 拒绝时保留消息。
- 使用当前分支的 upstream；未配置时推送到 origin 的同名分支。认证、Git 身份、hooks 和签名沿用 Git 设置。
- 没有新修改时仍推送已有本地提交。推送失败保留本地提交，解决问题后再次点击上传即可。
- 多仓库时优先使用点击按钮所属仓库，其次使用当前编辑文件所属仓库，否则显示仓库选择器。同一仓库上传时不接受重复操作。
- 上传成功表示 Git 推送成功；不代表部署已经完成。错误详情在输出面板的 `Scribune` 中。

扩展通过 Scribune 的 JSON Lines 接口调用同一个上传实现，文章创建与 Git 提交规则均由同一个二进制实现。它不会上传工作区以外的文件，也不会添加 API key 或提交消息生成服务。

## 开发

以下命令从本仓库根目录开始，先为当前平台构建 Scribune，再进入扩展目录测试和打包。需要 Python、Git、Node.js 和 npm：

```bash
cd tools/scribune
python3 -m venv .venv
.venv/bin/pip install -r requirements-build.txt
.venv/bin/pyinstaller --clean --noconfirm scribune.spec
cd ../scribune-plugin
npm ci
npm test
npm run package
```

在 `tools/scribune-plugin/` 中执行 `npm run package` 时，打包脚本将 `../scribune/dist/scribune`（Windows 为 `scribune.exe`）复制到 `bin/`，保留执行权限，并将带平台标记的 VSIX 写入 `dist/`，例如 `dist/scribune-0.5.0-darwin-arm64.vsix`。应在每个目标操作系统及架构上构建和打包，当前已验证的产物为 macOS ARM64。

源码为 JavaScript，无运行时 npm 依赖。`extension-tests/run.js` 提供真实 VS Code 扩展宿主测试，测试仓库由 `SCRIBUNE_TEST_REPO` 指定；测试直接运行插件内置二进制，不读取用户的 Scribune 路径配置。测试仓库须使用本地测试远端，勿指向生产仓库。

命令行协议和打包说明见 [Scribune 文档](../scribune/README.md)，仓库布局见[仓库说明](../../README.md)。
