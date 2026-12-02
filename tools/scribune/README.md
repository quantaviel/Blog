# Scribune 命令行程序

`scribune`（墨台）提供 `new` 和 `upload` 命令，分别用于创建文章和将修改提交、推送到 GitHub。后续构建部署由内容仓库已有的 GitHub Actions 执行。运行二进制只需系统 Git，上传使用已有的 GitHub 认证，无需 Python、Pandoc、站点配置或服务器凭据。

## 新建文章

在内容仓库或其子目录中运行：

```bash
scribune new binary-search --title "二分查找的区间"
```

也可通过 `--repo /path/to/private-blog` 指定仓库。程序创建 `posts/binary-search/index.md`：

```markdown
---
title: "二分查找的区间"
date: 2026-12-01
tags: []
categories: ""
description: ""
---

```

`date` 使用运行机器的当天日期，显式保存后不随后续编辑改变。标题支持中文、引号等字符；目录名决定文章网址，使用小写字母、数字与单个连字符，最长 80 字符，不能使用系统保留名称。文章目录已存在时直接报错，不覆盖或自动改名。

新建只写入文章文件，不自动暂存、提交或推送，因此不要求配置远端；编辑完成后运行 `scribune upload`。模板与当前生成器格式一致，`tags` 是列表，`categories` 是单个字符串。

## 上传文章

在内容仓库或其任意子目录中运行：

```bash
scribune upload
```

也可显式指定工作区：

```bash
/path/to/scribune upload --repo /path/to/private-blog
```

命令会从 Git 获取仓库根目录、当前分支和 upstream 配置，执行整个仓库的 `git add --all`，根据暂存区实际变更自动生成提交消息，再提交并推送。`.gitignore` 正常生效，已有暂存变更也会包含在提交中。Git 的身份、认证、commit hooks 和签名设置继续生效。

已有 upstream 时，使用对应远端和分支；没有 upstream 时，使用 `origin` 与当前同名分支，并在推送成功后建立跟踪关系。未配置远端时会在暂存和提交前报错。

自动消息示例：

```text
Upload content: update 1

提交时间：2026-12-01T20:00:00+08:00
变更文件：1 个

M "posts/binary-search/index.md" (+1/-1 行)
  文件修改时间：2026-12-01T19:58:00+08:00
  文章：二分查找的区间
  内容差异节选（新增、删除各最多 3 行，每行最多 180 字）：
    - 原来的边界条件说明。
    + 补充空数组和重复元素的边界条件说明。
```

时间均附带本机时区偏移。提交时间表示消息生成时间，文件修改时间来自文件系统，不是文章创建日期或可跨机器追溯的历史修改时间。删除文件不填造时间。文章标题和差异从暂存区读取，新增/删除文章摘取正文而非 Front Matter；二进制配图只记录文件信息。节选是实际差异，不使用外部 AI 服务推测修改意图。

消息正文列出全部变更文件；重命名记为删除旧文件并新增新文件。没有新修改时不创建空提交，但仍推送已有的本地提交，因此网络或认证问题解决后可以直接重新运行。空仓库没有修改时直接退出。

推送使用普通 Git 推送；远端领先或分叉时会失败，并保留本地提交，需自行同步后重试。合并、变基、拣选尚未完成、存在未解决冲突或处于 detached HEAD 时会在暂存前报错。

“上传成功”表示 Git 推送成功；请在 GitHub Actions 中查看后续部署结果。Scribune 不启动预览服务，也不连接部署服务器。

## 打包

以下命令从本仓库的 `tools/scribune/` 目录执行，构建环境需要 Python 和可安装 PyInstaller 的 pip。

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-build.txt
PYINSTALLER_CONFIG_DIR=/tmp/scribune-pyinstaller .venv/bin/pyinstaller --clean --noconfirm scribune.spec
./dist/scribune --version
```

产物为 `dist/scribune`，内置 Python 运行时，不包含博客生成器、主题或静态资源。各操作系统和架构分别在对应平台构建；Windows 产物名为 `dist/scribune.exe`。源码运行只需要 Python 3.9+ 标准库，例如 `python3 scribune.py upload`。

## 验证

在 `tools/scribune/` 目录运行。新建文章测试会调用[生成器](../../generator/README.md)，需要 Python 环境安装 Jinja2，并提供 Git 与 Pandoc。

```bash
python3 -m pip install -r ../../generator/requirements.txt
python3 -m unittest discover -s tests
SCRIBUNE_BINARY="$PWD/dist/scribune" python3 -m unittest discover -s tests
```

测试同时覆盖新建文章、拒绝覆盖已有目录，以及新文章的站点构建。上传测试使用临时工作区与本地 bare Git 远端，验证整个仓库的增改删、自动消息、upstream、首次推送、忽略文件、无变化重复执行，以及推送被拒绝后的重试，不向真实 GitHub 仓库写入测试提交。

## VS Code 扩展

`tools/scribune-plugin/` 提供名为 **Scribune** 的扩展，侧边栏包含“新建文章”“一键上传”和日志入口。点击“新建文章”后输入标题和目录名，生成文件会自动在编辑器中打开。安装对应平台的 VSIX 后即可使用，包内已包含 Scribune 二进制，无需配置程序路径。点击“Scribune 上传”会保存当前仓库文件，自动填写 Git 提交框，并复用 Scribune 提交、推送。详见 [扩展说明](../scribune-plugin/README.md)。

扩展使用 `scribune upload --repo PATH --json` 接口：stdout 输出 JSON Lines 的 `message`、`committed`、`uploaded` 或 `empty` 事件；普通日志和错误写入 stderr。`message` 在提交前发出，`committed` 在提交成功后发出，`uploaded` 只表示推送成功。

`scribune new SLUG --title TITLE --repo PATH --json` 返回一个 `created` 事件，包含文章的绝对路径、标题、目录名与日期，供扩展直接打开文件。

返回[仓库说明](../../README.md)。
