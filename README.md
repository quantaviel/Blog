# Markdown 静态博客模板

用 Markdown 写文章，构建后得到可直接托管的静态目录。内置中文全文搜索、标签、分类、年月归档和相邻文章导航。公式在构建时转为 MathML，浏览时无需加载公式服务。

## 从模板开始

复制项目到自己的仓库。如果维护者已将 GitHub 仓库标为 Template repository，也可以用 **Use this template** 创建独立副本。安装 Python 3.9+ 和 Pandoc 3.x，在项目根目录运行：

    python3 build.py
    python3 -m http.server 8000 --bind 127.0.0.1 --directory public

打开 http://127.0.0.1:8000/ 。编辑文章后重新构建，再刷新浏览器。

## 设置站点

在 site.json 中修改 title，它会显示在页头和浏览器标签页。部署在域名根目录时 base_path 留空，部署到 example.org/blog/ 时填 /blog。构建环境变量 BLOG_BASE_PATH 可以覆盖此值，例如本地以域名根目录预览：

    BLOG_BASE_PATH='' python3 build.py

## 添加文章

在 posts 下创建独立目录，目录名构成文章网址。例如 posts/my-first-post/index.md：

```markdown
---
title: 第一篇文章
date: 2026-01-15
tags: [笔记, 数学]
categories: [学习]
---

## 一条公式

行内公式 $a^2+b^2=c^2$。配图放在本目录，用 ![说明](figure.png) 引用。
```

title、date 必填，tags、categories 是可选列表。首页、归档和翻篇导航都使用 date。文章支持可信的原生 HTML，请只构建自己信任的内容。内附三篇示例，可在自己的副本中删除其目录并重新构建。

## 部署

**GitHub Pages 自动发布**。仓库需要具备 Pages 功能。先在 Settings → Pages 中选择 GitHub Actions，再在 Settings → Secrets and variables → Actions → Variables 中创建仓库变量 PUBLISH_PAGES，值为 true。推送到 main 或手动运行 Publish blog to GitHub Pages 即可发布。若使用其他生产分支，修改 .github/workflows/pages.yml 的分支名。工作流读取 Pages 提供的站点路径，兼容仓库子路径和自定义域名。启用前确认示例及文章都适合公开阅读。

**已有 Nginx 或其他静态主机**。按实际访问路径设置 base_path，运行 python3 build.py，把 public/ 的内容完整同步到该路径对应的独立站点目录。启用 index.html 作为目录首页。每次发布替换该站点的旧产物，以便删除的文章同步下线。服务器只需提供静态文件。

### 自有 Nginx 服务器自动发布

私有仓库可以直接使用这个工作流。GitHub Actions 读取仓库并生成静态文件，通过 SSH 和 rsync 将 `public/` 的内容同步到服务器。服务器只需要 Nginx、SSH 和 rsync。

1. **准备站点目录。** 例如，给博客单独建立 `/var/www/my-blog`，让 SSH 部署用户可写、Nginx 可读，并在对应的 Nginx 站点配置中使用 `root /var/www/my-blog;` 和 `index index.html;`。在该目录内执行 `touch .blog-deploy-target`，确认它专用于发布。工作流只向有此标记的目录同步，并清理其中已从构建产物删除的文件。证书、上传文件和其他站点内容请放在目录之外。
2. **配置部署密钥。** 在本地生成专用密钥，例如 `ssh-keygen -t ed25519 -f ./blog-deploy-key -N ''`（在仓库外执行）。把公钥加入部署用户的 `~/.ssh/authorized_keys`。该用户只需写入博客目录。用可信渠道核实服务器 SSH 主机公钥，例如向管理员获取主机指纹后，与本机首次连接显示的指纹核对。
3. **填写仓库配置。** 在 GitHub 的 **Settings → Secrets and variables → Actions** 中，按照下表分别添加 Repository variables 和 Repository secrets。

| 类型 | 名称 | 填写内容 |
|---|---|---|
| Variable | `NGINX_HOST` | SSH 公网域名或 IPv4 地址，例如 `blog.example.org` |
| Variable | `NGINX_PORT` | SSH 端口，可省略，默认 22 |
| Variable | `NGINX_USER` | 服务器部署用户名 |
| Variable | `NGINX_DIR` | 服务器上的站点绝对路径，例如 `/var/www/my-blog`。路径段可含英文字母、数字、点、短横线和下划线 |
| Secret | `NGINX_SSH_KEY` | 部署私钥全文，包括首尾行和换行 |
| Secret | `NGINX_KNOWN_HOSTS` | 已验证的 OpenSSH known_hosts 记录，例如 `blog.example.org ssh-ed25519 AAAA…`。非默认端口使用 `[blog.example.org]:2222 ssh-ed25519 AAAA…`，填写时替换为完整真实公钥 |
| Variable | `PUBLISH_NGINX` | 填 `true` 启用工作流 |

4. **发布。** 在 `site.json` 中按浏览器访问地址设置 `base_path`。独立域名留空即可。提交后推送到 `main`，或在 Actions 中手动运行 **Publish blog to Nginx**。构建成功后才开始同步，文章更新无需重载 Nginx。其他生产分支可修改 [.github/workflows/nginx.yml](.github/workflows/nginx.yml) 的分支名。仅使用自有服务器时，保持 `PUBLISH_PAGES` 未设置即可。

## 项目结构

- site.json 保存站点名称和部署路径。
- posts/ 保存文章源文件和各自的图片。
- build.py 负责从 Markdown 生成页面和搜索索引。
- assets/ 保存样式以及目录和搜索交互脚本。
- public/ 是每次构建重新生成的发布目录，手工修改会在下次构建时丢失。
