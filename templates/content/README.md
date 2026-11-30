# 博客文章

文章放在 posts/文章目录/index.md，配图放在对应目录，使用相对路径引用。

文章头部的 title 必填，tags 和 categories 为可选列表。tags 可以有多个标签，categories 最多只能填写一个分类，例如 categories: [生活]；多分类会导致构建报错。date 可省略，省略时使用文章首次加入 Git 的作者时间，并按站点时区转换为日期。后续修改正文不会改变日期。迁移旧文时填写 YYYY-MM-DD 格式的 date 以保留原日期。

推送 main 后，GitHub Actions 通知服务器拉取该提交、生成网站，并在成功后切换线上目录。工作流首次使用需要配置服务器、仓库变量和 Secrets，步骤见生成器仓库的 README。

生成器与站点配置由服务器单独维护。日常只需编辑 posts/，提交并推送。
