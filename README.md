# Markdown 博客生成器

这个仓库维护生成器、样式和部署工具。文章与配图放在独立的内容仓库，日常只需编辑文章并推送。

发布流程为「内容仓库 push → GitHub Actions 发送提交 SHA → 服务器拉取完整内容历史 → 固定版本生成器构建 → 切换站点目录」。生成器更新需要单独升级服务器版本。

支持数学公式、代码高亮与行号、表格、文章目录、标签、分类、创建日期归档、标题与正文搜索、相邻文章导航。
代码块右上角悬浮“复制”按钮，不额外预留空间。平时完全透明，鼠标移到按钮自身或键盘聚焦按钮时显示按钮和文字。只复制代码正文，保留缩进和换行，不包含行号。剪贴板功能需要通过 HTTPS 或 localhost 访问，并在点击后显示复制结果。

## 目录

| 路径 | 用途 |
|---|---|
| build.py、assets/、math.lua、line-numbers.lua | 生成器与共用功能资源 |
| themes/ | 主题模板与样式 |
| requirements.txt | Python 模板依赖 |
| examples/site.json | 站点配置示例 |
| examples/content/posts/ | 本地渲染示例文章 |
| templates/content/ | 内容仓库起始文件，包含固定发布工作流 |
| deploy/publish.py | 服务器拉取、构建及原子发布脚本 |
| deploy/deploy.example.json | 服务器部署配置示例 |
| deploy/nginx.conf | Nginx 站点配置示例 |
| public/ | 本地生成产物，由 Git 忽略 |

## 本地预览

需要 Python 3.9+、Pandoc 3.x、Jinja2，以及用于读取文章历史的 Git。

~~~bash
git clone https://github.com/quantaviel/Blog.git blog-generator
cd blog-generator
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python3 build.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory public
~~~

打开 http://127.0.0.1:8000/ 可查看自带示例。预览自己的内容仓库时，使用绝对路径指定内容和配置。

~~~bash
BLOG_CONTENT_DIR=/path/to/blog-content \
BLOG_CONFIG=/path/to/site.json \
python3 build.py
~~~

修改文章后重新生成并刷新浏览器。构建会替换整个输出目录。本地清理时可删除 public/ 后重新构建。

## 创建内容仓库

在 GitHub 创建一个空仓库，例如 YOUR_ACCOUNT/blog-content，可以选择私有仓库。将下面命令中的仓库地址替换为自己的值。

~~~bash
mkdir ../blog-content
cp -R templates/content/. ../blog-content/
cd ../blog-content
git init -b main
git add .
git commit -m "Create blog content repository"
git remote add origin git@github.com:YOUR_ACCOUNT/blog-content.git
git push -u origin main
~~~

这时发布开关尚未开启，完成服务器和 Secrets 配置后再启用。内容仓库保留 posts/、README、.gitignore 和 .github/workflows/publish.yml。日常只需修改 posts/。删除 welcome 示例后，至少保留一个 posts/文章目录/index.md，使 Git 能保存 posts/ 目录。

## 文章与日期

每篇文章放在 posts/唯一名称/index.md，图片放在同一目录，使用相对路径引用。
建议文章目录和图片文件名使用英文、数字与连字符，文章标题仍可用中文。目录名直接决定文章网址；更改已发布目录时，需在 Nginx 为旧网址配置跳转。
文章小节锚点由 Pandoc 按标题文字生成，保留中文，目录链接同步指向对应小节。重复标题会自动添加后缀以区分；也可在 Markdown 标题后用 {#custom-id} 显式指定锚点。
首页、标签内文章、分类内文章、归档及搜索结果统一展示为：左侧日期，右侧依次为标题、可点击的方块标签、可选的文章 description。未填写 description 时该行留白，不自动截取正文。description 写在文章 Front Matter 中（与站点配置的同名字段分别使用）。首页、标签和分类内按创建日期倒序排列；归档保留年月分组；搜索保留标题匹配优先的排序。
所有文章列表按 posts_per_page 分页，默认每页 10 篇，只有多页时显示分页控件。静态列表的第一页保留原网址，后续页使用 page/2/、page/3/ 等路径；归档按全部文章分页后在每页内显示年月分组。搜索按匹配结果分页，修改关键词时回到第一页。标签词云和分类名称索引不属于文章列表，不分页。
分页显示当前页及前后各 3 页的可点击页码并高亮当前页，超出范围的页码用省略号表示。<<、<、>、>> 分别跳到第一页、上一页、下一页和最后一页。到达边界时，对应的首尾或前后按钮置灰且不可点击。

~~~markdown
---
title: 第一篇文章
tags: [笔记, 数学]
categories: [学习]
---

## 勾股定理

行内公式 $a^2+b^2=c^2$。

![示意图](figure.png)
~~~

title 必填，tags、categories 为可选列表。tags 可以填写多个标签；categories 最多只能填写一个分类（例如 categories: [学习]），也可以省略或写为空列表。填写多个不同分类会导致构建失败，错误信息会指出文章路径。date 可以填写 YYYY-MM-DD，也可以省略。

- 显式 date 始终优先，适合迁移旧文章和手动指定创建日期。
- 省略时使用文章首次加入 Git 的作者时间，按站点 timezone 转为日期。
- 修改正文不改变首次提交日期，首页、归档、翻篇顺序均使用同一日期。
- 自动推导需要完整历史。服务器脚本完整克隆仓库，未提交的新文章在本地应先提交或填写 date。
- Git 对改名的追踪依赖相似度。批量迁移或重写历史前应填写原 date。

代码块使用三个反引号加语言名，例如 python。表格支持左、中、右对齐。公式手动编号使用与 Typora 和 VS Code 数学预览兼容的语法。

~~~markdown
$$
a^2+b^2=c^2 \tag{1}
$$
~~~

普通公式默认无编号。多行公式使用 aligned，将整块公式的 tag 放在 end{aligned} 后。公式由随网站提供的 KaTeX 0.19.1 脚本和字体渲染，支持原生 tag 编号，公式居中、编号靠右。构建服务器需要 Python（含 Jinja2）、Git 和 Pandoc。更多写法见 [示例文章](examples/content/posts/writing-guide/index.md)。文章支持原生 HTML，发布内容会公开展示。

标签页以词云展示标签，字号随对应文章数量变化。点击标签可进入该标签的独立文章列表，列表按创建日期倒序排列。文章头部的标签链接也指向对应列表。

分类首页展示全部分类与文章数量，点击分类进入独立页面，按创建日期倒序列出文章。文章头部的分类链接可直接进入对应列表。

## 站点配置

将 examples/site.json 复制为自己的配置文件。服务器上放在 /etc/blog/site.json，与内容仓库单独维护。

| 字段 | 示例默认值 | 说明 |
|---|---|---|
| title | 个人博客 | 页头与浏览器标题中的站点名称 |
| subtitle | 省略 | 可选页头副标题 |
| description | 省略 | 可选页面描述元数据 |
| author | 省略 | 可选作者元数据 |
| theme | default | 构建时选择 themes/ 下的主题，可选 default、journal |
| base_path | 空字符串 | 域名根目录留空，子路径使用 /blog |
| posts_per_page | 10 | 所有文章列表每页显示的篇数，必须为正整数；省略时默认 10 |
| favicon | favicon.svg | 相对于静态资源目录的 SVG、PNG 或 ICO 图标路径 |
| code_line_numbers | true | 代码块显示行号 |
| table_full_width | true | 表格铺满正文宽度 |
| images_centered | true | 图片与图注居中 |
| timezone | Asia/Shanghai | 首次 Git 提交时间使用的 IANA 时区 |

| 环境变量 | 默认值 | 用途 |
|---|---|---|
| BLOG_CONTENT_DIR | examples/content | 内容仓库目录 |
| BLOG_CONFIG | examples/site.json | 站点配置 JSON 路径 |
| BLOG_OUTPUT_DIR | public | 专用于构建产物的目录，构建成功后整体替换 |
| BLOG_ASSETS_DIR | 生成器 assets | 自定义资源目录，构建时覆盖 assets/ 同名资源；其中 style.css 在主题样式后加载 |
| BLOG_BASE_PATH | 配置中的 base_path | 临时覆盖访问路径 |

自定义图标可放到 /etc/blog/assets/logo.png，将 favicon 改为 logo.png。修改服务器上的配置后，可手动运行内容仓库的 Actions 重新发布。日期时区只影响从 Git 自动推导的日期。

## 切换与开发主题

在站点配置中设置 `"theme": "default"` 或 `"theme": "journal"`，然后重新构建。省略 theme 时使用 default，未知名称或缺少必需模板会使构建失败，已有输出保持不变。

- **default**：保留原有顶部导航、按日期排列的文章列表和正文左侧目录。
- **journal**：桌面端左侧站点导航、双列文章卡片和正文右侧目录；较窄屏幕目录放到正文上方，手机上导航和文章列表改为纵向布局。

主题不改变文章内容格式、URL、排序、分页规则和搜索索引。服务器修改 `/etc/blog/site.json` 后，重新触发已有发布流程即可切换；首次升级须先安装 Jinja2 并升级固定的生成器版本。主题随生成器一起版本化，内容仓库无需增加文件。

每套主题为 `themes/<名称>/templates/` 与 `themes/<名称>/assets/`。主题名使用小写字母开头的小写字母、数字或连字符。复制一套完整主题开发即可；没有跨主题继承、模板回退或 Python 插件入口。主题资源输出到 `/theme/`（自动带 base_path），共用脚本和 KaTeX 输出到 `/assets/`。站点自定义 `style.css` 作为额外样式在主题之后加载，不再替代整份默认主题样式。

模板统一使用 Jinja2，普通字段自动转义；仅 Pandoc 生成的标题 HTML、正文 HTML 和目录 HTML 作为可信 HTML 传入。文章本身支持原生 HTML，应只发布可信内容。模板分工如下：

| 模板 | 职责与页面数据 |
|---|---|
| base.html | 公共页面外壳；site、base、icon_url、theme_url、navigation、title、custom_style |
| post.html | 文章页；post、rendered_title、body、toc、terms、neighbors、article_classes |
| listing.html | 首页和标签／分类文章列表；posts、back、pagination |
| archive.html | 按月份分组的归档；months、pagination |
| terms.html | 标签词云或分类入口；kind、terms（名称、URL、数量、字号） |
| search.html | 搜索表单、结果容器及候选卡片；posts、page_size |
| cards.html | 文章卡片宏，供列表、归档和搜索复用 |
| pagination.html | 核心算好的分页控件数据，包括 URL、当前页、禁用状态与省略标记 |

核心负责所有文章处理和链接计算，主题只渲染数据。共用脚本使用以下 DOM 约定，调整布局时须保留：

- 文章容器 `data-article`：公式、表格滚动和代码复制的作用范围。
- 目录 `<details data-contents>`：控制手机折叠；无目录时可以省略。
- 搜索输入 `data-search-input`；结果 `#results`，并设置 `data-page-size`。
- 搜索状态 `#status`、分页 `#search-pagination`、候选模板 `template#search-posts`。
- 每个候选卡片根元素设置 `data-post-url`，值为对应文章 URL；结果容器须能容纳相同卡片结构。

## 配置服务器

发布脚本适用于 Linux，依赖 Git、Python 3.9+、Jinja2 和 Pandoc 3.x。下面以全新 Ubuntu 24.04 服务器、main 分支、blog.example.com 和 /var/www/blog 为例。替换域名、仓库名和路径后执行。脚本通过 Python 标准库加锁。

### 1. 安装生成器和站点配置

~~~bash
sudo apt-get update
sudo apt-get install -y git python3 python3-jinja2 pandoc nginx
sudo useradd --create-home --shell /bin/bash blog-deploy
sudo git clone https://github.com/quantaviel/Blog.git /opt/blog-generator
sudo git -C /opt/blog-generator checkout --detach origin/main
sudo install -d -m 755 /etc/blog /etc/blog/assets
sudo cp /opt/blog-generator/examples/site.json /etc/blog/site.json
sudo cp /opt/blog-generator/deploy/deploy.example.json /etc/blog/deploy.json
sudo install -d -o blog-deploy -g blog-deploy -m 755 /var/lib/blog
sudo install -d -o blog-deploy -g blog-deploy -m 700 /home/blog-deploy/.ssh
~~~

安装时的生成器提交已固定。记录 git -C /opt/blog-generator rev-parse HEAD 的结果，以便复现或升级。

编辑 /etc/blog/site.json 和 /etc/blog/deploy.json。

| 部署配置字段 | 含义 |
|---|---|
| content_repo | 自己的内容仓库 SSH 地址 |
| branch | 内容仓库发布分支，默认 main |
| generator_dir | 固定版本生成器目录 |
| state_dir | 完整 Git 历史、构建锁和发布版本所在的持久化目录 |
| site_config | 站点配置文件绝对路径 |
| assets_dir | 自定义资源目录，省略或留空时使用生成器默认资源 |
| ssh_key | 服务器读取内容仓库的专用私钥路径 |
| known_hosts | 已核验的 GitHub SSH 主机记录文件 |

模板中的路径与上述安装命令对应。先修改 content_repo 为自己的仓库地址。仅使用默认图标时，assets_dir 对应的空目录可以保留。

### 2. 授权服务器只读拉取内容仓库

服务器与 GitHub Actions 分别使用自己的密钥。在服务器生成内容仓库读取密钥。

~~~bash
sudo -u blog-deploy ssh-keygen -t ed25519 -N '' \
  -C blog-content-readonly -f /home/blog-deploy/.ssh/content_key
sudo cat /home/blog-deploy/.ssh/content_key.pub
~~~

把公钥添加到内容仓库的 Settings → Deploy keys，保留只读权限。可以先采集 GitHub 主机记录，再将指纹与官方文档核对，通过后设置文件权限。官方公钥和指纹见 [GitHub SSH 文档](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints)。

~~~bash
ssh-keyscan -t ed25519 github.com | sudo tee /home/blog-deploy/.ssh/known_hosts >/dev/null
sudo ssh-keygen -lf /home/blog-deploy/.ssh/known_hosts
# 与官方指纹核对一致后继续
sudo chown blog-deploy:blog-deploy /home/blog-deploy/.ssh/known_hosts
sudo chmod 600 /home/blog-deploy/.ssh/known_hosts
~~~

### 3. 授权 Actions 调用固定发布命令

在自己电脑上、仓库目录外生成 Actions 登录服务器的密钥。

~~~bash
ssh-keygen -t ed25519 -N '' -C blog-actions -f ./blog-actions-key
scp ./blog-actions-key.pub YOUR_ADMIN@YOUR_SERVER:/tmp/blog-actions-key.pub
~~~

在服务器为新建的 blog-deploy 用户配置该公钥。下面这条记录将登录操作限制为固定脚本，SHA 由脚本校验。

~~~bash
printf 'restrict,command="/usr/bin/python3 /opt/blog-generator/deploy/publish.py /etc/blog/deploy.json" %s\n' \
  "$(cat /tmp/blog-actions-key.pub)" \
  | sudo tee /home/blog-deploy/.ssh/authorized_keys >/dev/null
sudo chown blog-deploy:blog-deploy /home/blog-deploy/.ssh/authorized_keys
sudo chmod 600 /home/blog-deploy/.ssh/authorized_keys
~~~

### 4. 配置 Nginx 和 HTTPS

创建站点链接，并复制 Nginx 示例。

~~~bash
sudo ln -s /var/lib/blog/current /var/www/blog
sudo cp /opt/blog-generator/deploy/nginx.conf /etc/nginx/conf.d/blog.conf
~~~

将配置中的 blog.example.com 改为自己的域名。首次发布后，脚本会生成 /var/lib/blog/current。检查并重载 Nginx。

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

将域名 DNS A/AAAA 记录指向服务器，让 Nginx 能接收公网 80、443 端口，再按服务器的证书管理方式启用 HTTPS。使用 Certbot 时可执行下面的命令，并按提示完成签发，确认自动续期任务可用。

~~~bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot --nginx -d blog.example.com --redirect
sudo systemctl list-timers --all | grep certbot
~~~

上述 Nginx 示例将博客托管于域名根目录，base_path 应留空。子路径部署还需要让对应 URL 路径映射到生成目录，并调整 Nginx 的 location。

## 配置内容仓库的 Actions

在内容仓库 Settings → Secrets and variables → Actions 中添加以下配置。

| 类型 | 名称 | 内容 |
|---|---|---|
| Variable | NGINX_HOST | 服务器公网域名或 IPv4 地址 |
| Variable | NGINX_PORT | SSH 端口，省略时为 22 |
| Variable | NGINX_USER | blog-deploy |
| Variable | PUBLISH_NGINX | true，最后启用 |
| Secret | NGINX_SSH_KEY | 本机生成的 blog-actions-key 私钥全文 |
| Secret | NGINX_KNOWN_HOSTS | 已核验的服务器 SSH known_hosts 记录 |

主机记录填写服务器的完整真实公钥。默认端口记录形如 blog.example.com ssh-ed25519 AAAA…，非默认端口形如 [blog.example.com]:2222 ssh-ed25519 AAAA…。通过服务器管理员或可信 SSH 会话核验主机公钥与指纹后填写。

服务器发布目录由 /etc/blog/deploy.json 和 Nginx 配置决定。私钥保存为 Actions Secret，公钥安装在服务器。工作流权限只需 contents: read，内容仓库允许执行 Actions 即可。

启用开关后推送 main，或在 Actions 中手动运行 Publish blog to Nginx。若更改发布分支，需同时修改工作流的 branches 和服务器配置的 branch。

## 验证、维护与恢复

首次发布后检查以下结果。

1. Actions 显示成功，日志包含已发布的提交 SHA。
2. 打开网站检查名称、图标、文章、图片、公式和搜索。
3. 添加一篇省略 date 的文章，提交后检查日期；再次修改该文，日期应保持一致。
4. 修改后推送，即可触发下一次服务器构建。构建期间线上继续使用已发布目录。

脚本使用完整 Git 历史、跨进程锁和独立工作树。构建前后都会检查分支头，过期请求跳过。失败的构建产物会清理，成功的版本保留在 state_dir/releases/，当前线上目录由 state_dir/current 指向。

查看当前发布提交时，先运行 readlink -f /var/lib/blog/current 得到 site 路径，再读取其父目录中的 commit 文件。备份 /etc/blog/、部署密钥和内容仓库。释放磁盘时保留当前版本，再手动清理其他旧发布目录。

升级生成器前确保 Python 依赖已安装（Ubuntu 可使用 `sudo apt-get install -y python3-jinja2`；虚拟环境使用 `python -m pip install -r requirements.txt`）。发布脚本与构建使用同一 Python 解释器。升级生成器时，在 /opt/blog-generator 中获取并检出一个经过验证的明确提交，再手动触发内容仓库工作流。回退生成器同样检出旧提交并重新发布。更换内容仓库时，使用新的 state_dir，让完整 Git 历史与仓库保持对应。

本地检查生成器与发布脚本，可执行以下命令。

~~~bash
python3 build.py
python3 -m unittest discover -s tests
~~~
