# Markdown 博客与 Quark

文章与配图放在独立的内容仓库；本仓库维护站点生成器、部署工具，以及创建和上传文章的 Quark CLI / VS Code 扩展。

日常流程为「Quark 新建或编辑文章 → Git 提交并推送 → 内容仓库 GitHub Actions 发送提交 SHA → 服务器拉取完整历史 → 固定版本生成器构建 → 原子切换站点目录」。站点配置和生成器版本由服务器单独维护。

## 仓库布局

| 路径 | 职责与说明 |
|---|---|
| [`generator/`](generator/README.md) | 站点构建核心、主题、静态资源、示例和内容仓库模板 |
| [`tools/quark/`](tools/quark/README.md) | `quark new` / `quark upload` 命令与二进制打包 |
| [`tools/blog-plugin/`](tools/blog-plugin/README.md) | 内置 Quark 二进制的 VS Code 扩展，提供独立侧边栏 |
| [`tools/deploy/`](tools/deploy/README.md) | 服务器发布脚本、部署配置与 Nginx 示例 |

测试放在所属组件的 `tests/`（扩展为 `test/` 与 `extension-tests/`）。站点输出为 `generator/public/`，CLI 构建输出为 `tools/quark/build/` 与 `tools/quark/dist/`，扩展包输出为 `tools/blog-plugin/dist/`；这些产物均由 Git 忽略。

## 构建示例站点

需要 Python 3.9+、Git、Pandoc 3.x。以下命令从克隆仓库开始，在 `generator/` 中安装依赖并构建：

~~~bash
git clone https://github.com/quantaviel/Blog.git blog-generator
cd blog-generator/generator
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python3 build.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory public
~~~

打开 http://127.0.0.1:8000/ 查看示例；修改内容后重新构建并刷新浏览器。文章格式、配置、主题开发和创建内容仓库的步骤见[生成器文档](generator/README.md)。服务器与 GitHub Actions 配置见[部署文档](tools/deploy/README.md)。

## 创建与上传文章

安装 [Quark 二进制](tools/quark/README.md#打包)后，在文章 Git 仓库或其子目录运行：

~~~bash
quark new binary-search --title "二分查找的区间"
# 编辑 posts/binary-search/index.md 后上传
quark upload
~~~

`new` 创建带标题、当天日期、标签、分类和描述的文章。`upload` 暂存整个仓库，按实际差异生成包含文件修改时间和内容节选的提交消息，提交并推送到当前分支配置的远端。GitHub Actions 负责后续部署。也可安装[内置二进制的 VS Code 扩展](tools/blog-plugin/README.md)，在 Quark 侧边栏执行操作。

## 开发检查

从仓库根目录运行，Python 环境须已安装 `generator/requirements.txt`；生成器及集成测试还需要 Git、Pandoc 和 Node.js。CLI 二进制打包、二进制测试和扩展打包分别见各组件文档。

~~~bash
python3 -m unittest discover -s generator/tests
python3 -m unittest discover -s tools/deploy/tests
python3 -m unittest discover -s tools/quark/tests
npm --prefix tools/blog-plugin ci
npm --prefix tools/blog-plugin test
~~~

## 从旧布局迁移

此次整理只改变仓库路径，没有修改远端服务器。已有服务器升级生成器时，必须将 `/etc/blog/deploy.json` 的 `generator_dir` 改为 `/opt/blog-generator/generator`，并将 SSH 固定命令中的脚本路径改为 `/opt/blog-generator/tools/deploy/publish.py`。完整路径对照与迁移步骤见[部署文档](tools/deploy/README.md#已有安装的目录迁移)。
