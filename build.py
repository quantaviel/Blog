"""Build the static blog using Pandoc and Python 3.9+."""
import json
import os
import shutil
import subprocess
from collections import defaultdict
from datetime import date, datetime
from zoneinfo import ZoneInfo
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
CONTENT = Path(os.environ.get('BLOG_CONTENT_DIR', ROOT / 'examples' / 'content')).resolve()
OUTPUT = Path(os.environ.get('BLOG_OUTPUT_DIR', ROOT / 'public')).resolve()
CONFIG = json.loads(Path(os.environ.get('BLOG_CONFIG', ROOT / 'examples' / 'site.json')).read_text(encoding='utf-8'))
PAGE_SIZE = CONFIG.get('posts_per_page', 10)
if type(PAGE_SIZE) is not int or PAGE_SIZE < 1:
    raise ValueError('posts_per_page 应为正整数')
TIMEZONE = ZoneInfo(CONFIG.get('timezone', 'Asia/Shanghai'))
CODE_OPTIONS = ('--lua-filter', str(ROOT / 'line-numbers.lua')) if CONFIG.get('code_line_numbers', False) else ()
ARTICLE_CLASSES = []
if CONFIG.get('table_full_width', False):
    ARTICLE_CLASSES.append('tables-full-width')
if CONFIG.get('images_centered', True):
    ARTICLE_CLASSES.append('images-centered')
TABLE_CLASS = f' class="{" ".join(ARTICLE_CLASSES)}"'
SITE_TITLE = escape(CONFIG['title'])
BASE = os.environ.get('BLOG_BASE_PATH', CONFIG['base_path']).rstrip('/')
if BASE and (not BASE.startswith('/') or any(part in ('', '.', '..') for part in BASE[1:].split('/'))):
    raise ValueError('base_path 应为空字符串或以 / 开头的站点路径')
BASE = quote(BASE)
CUSTOM_ASSETS = Path(os.environ['BLOG_ASSETS_DIR']).resolve() if os.environ.get('BLOG_ASSETS_DIR') else ROOT / 'assets'
icon = Path(CONFIG.get('favicon', 'favicon.svg'))
if icon.is_absolute() or '..' in icon.parts or not any((directory / icon).is_file() for directory in (CUSTOM_ASSETS, ROOT / 'assets')):
    raise ValueError('favicon 应指向 assets 目录内的图标文件')
ICON_URL = f'{BASE}/assets/{quote(icon.as_posix())}'
SITE_METADATA = ''.join(
    f'<meta name="{key}" content="{escape(CONFIG[key], quote=True)}">'
    for key in ('description', 'author') if CONFIG.get(key)
)
SITE_SUBTITLE = f'<p class="meta">{escape(CONFIG["subtitle"])}</p>' if CONFIG.get('subtitle') else ''
NAV = '<nav>' + ''.join(
    f'<a href="{BASE}/{path}">{label}</a>'
    for path, label in [('', '首页'), ('tags/', '标签'), ('categories/', '分类'),
                        ('archive/', '归档'), ('search/', '搜索')]
) + '</nav>'


class ArticleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.in_article = False

    def handle_starttag(self, tag, attrs):
        if tag == 'article':
            self.in_article = True

    def handle_endtag(self, tag):
        if tag == 'article':
            self.in_article = False
        elif self.in_article and tag in ('p', 'li', 'div', 'br'):
            self.parts.append(' ')

    def handle_data(self, data):
        if self.in_article:
            self.parts.append(data)


def creation_date(src):
    shallow = subprocess.check_output(
        ['git', 'rev-parse', '--is-shallow-repository'], cwd=CONTENT, text=True
    ).strip()
    if shallow == 'true':
        raise ValueError('推导文章日期需要完整 Git 历史，请拉取完整历史')
    timestamps = subprocess.check_output(
        ['git', 'log', '--follow', '--diff-filter=A', '--format=%aI', '--',
         src.relative_to(CONTENT).as_posix()],
        cwd=CONTENT, text=True,
    ).splitlines()
    if not timestamps:
        raise ValueError(f'{src}: 缺少 date 且尚未提交到 Git')
    return datetime.fromisoformat(timestamps[-1]).astimezone(TIMEZONE).date().isoformat()


def page(out, path, title, body):
    target = out / path / 'index.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{SITE_METADATA}<title>{escape(title)} · {SITE_TITLE}</title><link rel="icon" href="{ICON_URL}"><link rel="stylesheet" href="{BASE}/assets/vendor/katex/katex.min.css"><link rel="stylesheet" href="{BASE}/assets/style.css"><header><strong>{SITE_TITLE}</strong>{SITE_SUBTITLE}{NAV}</header><main>{body}</main></html>', encoding='utf-8')


def term_slug(name):
    return sha256(name.encode('utf-8')).hexdigest()


def listing(posts):
    items = []
    for post in posts:
        tags = ''.join(
            f'<a href="{BASE}/tags/{term_slug(name)}/">{escape(name)}</a>'
            for name in post['tags']
        )
        items.append(
            f'<li><time datetime="{post["date"]}">{post["date"]}</time><div>'
            f'<h2><a href="{post["url"]}">{escape(post["title"])}</a></h2>'
            f'<div class="post-tags">{tags}</div>'
            f'<p class="post-description">{escape(post["description"])}</p></div></li>'
        )
    return '<ul class="post-list">' + ''.join(items) + '</ul>'


def archive_listing(posts):
    months = defaultdict(list)
    for post in posts:
        months[post['date'][:7]].append(post)
    return ''.join(f'<h2 id="{month}">{month}</h2>' + listing(items)
                   for month, items in months.items())


def paginated_listing(out, path, title, intro, posts, render=listing):
    path = Path(path)
    total = max(1, (len(posts) + PAGE_SIZE - 1) // PAGE_SIZE)
    def location(number):
        return path if number == 1 else path / 'page' / str(number)
    def href(number):
        relative = location(number).as_posix()
        if relative == '.':
            relative = ''
        return BASE + '/' + (relative + '/' if relative else '')
    for number in range(1, total + 1):
        navigation = []
        if total > 1:
            def control(label, symbol, target, enabled, rel=''):
                if not enabled:
                    return f'<span aria-label="{label}" aria-disabled="true">{escape(symbol)}</span>'
                relation = f' rel="{rel}"' if rel else ''
                return f'<a aria-label="{label}"{relation} href="{href(target)}">{escape(symbol)}</a>'
            navigation.append(control('第一页', '<<', 1, number > 1))
            navigation.append(control('上一页', '<', number - 1, number > 1, 'prev'))
            first_number = max(1, number - 3)
            last_number = min(total, number + 3)
            if first_number > 1:
                navigation.append('<span class="pagination-gap" aria-label="省略页码">…</span>')
            for target in range(first_number, last_number + 1):
                current = ' aria-current="page"' if target == number else ''
                navigation.append(f'<a aria-label="第 {target} 页"{current} href="{href(target)}">{target}</a>')
            if last_number < total:
                navigation.append('<span class="pagination-gap" aria-label="省略页码">…</span>')
            navigation.append(control('下一页', '>', number + 1, number < total, 'next'))
            navigation.append(control('最后一页', '>>', total, number < total))
        pager = '<nav class="pagination" aria-label="文章分页">' + ''.join(navigation) + '</nav>' if navigation else ''
        page(out, location(number), title, intro
             + render(posts[(number - 1) * PAGE_SIZE:number * PAGE_SIZE]) + pager)


def build(out, temp):
    if not (CONTENT / 'posts').is_dir():
        raise ValueError(f'{CONTENT}: 内容仓库缺少 posts/ 目录')
    shutil.copytree(ROOT / 'assets', out / 'assets')
    if CUSTOM_ASSETS != ROOT / 'assets':
        shutil.copytree(CUSTOM_ASSETS, out / 'assets', dirs_exist_ok=True)
    template = temp / 'post.html'
    template.write_text(f'<div class="reading"><aside><details open><summary>文章目录</summary>$table-of-contents$</details></aside><article{TABLE_CLASS}><h1>$title$</h1>$body$</article></div><script defer src="{BASE}/assets/vendor/katex/katex.min.js"></script><script defer src="{BASE}/assets/math.js"></script><script src="{BASE}/assets/contents.js"></script>')
    posts = []
    pages = {}
    groups = {key: defaultdict(list) for key in ('tags', 'categories')}
    for src in sorted((CONTENT / 'posts').glob('*/index.md')):
        def convert(*args):
            return subprocess.check_output(['pandoc', str(src), '--from=markdown', *args], text=True)
        doc = json.loads(convert('--to=json'))
        meta = doc['meta']
        # Ask Pandoc to stringify metadata so formatted titles retain their text.
        def plain(value):
            data = {'pandoc-api-version': doc['pandoc-api-version'], 'meta': {},
                    'blocks': [{'t': 'Plain', 'c': value['c']}]}
            return subprocess.check_output(['pandoc', '-f', 'json', '-t', 'plain', '--wrap=none'],
                                           input=json.dumps(data), text=True).strip()
        title = plain(meta['title'])
        created = date.fromisoformat(plain(meta['date'])).isoformat() if 'date' in meta else creation_date(src)
        dest = Path('posts') / src.parent.name
        description = plain(meta['description']) if 'description' in meta else ''
        post = dict(title=title, date=created, url=BASE + '/' + quote(dest.as_posix()) + '/',
                    body='', description=description, tags=[])
        posts.append(post)
        labels = []
        for key in ('tags', 'categories'):
            values = meta.get(key, {'t': 'MetaList', 'c': []})
            if values['t'] != 'MetaList':
                raise ValueError(f'{src}: {key} 应为列表')
            names = list(dict.fromkeys(map(plain, values['c'])))
            if key == 'tags':
                post['tags'] = names
            for name in names:
                groups[key][name].append(post)
            if names:
                links = []
                for name in names:
                    href = f'{BASE}/{key}/{term_slug(name)}/'
                    links.append(f'<a href="{href}">{escape(name)}</a>')
                labels.append(('标签' if key == 'tags' else '分类') + '：' + '、'.join(links))
        body = convert('--to=html5', '--katex', '--toc', '--toc-depth=6', '--template', str(template),
                       '--lua-filter', str(ROOT / 'math.lua'), *CODE_OPTIONS)
        article = ArticleText()
        article.feed(body)
        post["body"] = " ".join("".join(article.parts).split())
        body = body.replace('</h1>', '</h1><p class="meta">' + ' · '.join([created, *labels]) + '</p>', 1)
        shutil.copytree(src.parent, out / dest, ignore=lambda path, files: ['index.md'] if Path(path) == src.parent else [])
        pages[post["url"]] = (dest, body)
    posts.sort(key=lambda p: p['date'], reverse=True)
    for i, post in enumerate(posts):
        dest, body = pages.pop(post['url'])
        links = []
        for j, rel, label in [(i + 1, 'prev', '上一篇'), (i - 1, 'next', '下一篇')]:
            if 0 <= j < len(posts):
                neighbor = posts[j]
                links.append(f'<a rel="{rel}" href="{neighbor["url"]}">{label}：{escape(neighbor["title"])}</a>')
        if links:
            before, end, after = body.rpartition('</article>')
            body = before + '<nav class="neighbors" aria-label="相邻文章">' + ''.join(links) + '</nav>' + end + after
        page(out, dest, post['title'], body)
    paginated_listing(out, '', '最近文章', '<h1>最近文章</h1>', posts)
    cloud = []
    largest = max((len(items) for items in groups['tags'].values()), default=1)
    for name, items in sorted(groups['tags'].items(), key=lambda term: (-len(term[1]), term[0])):
        slug = term_slug(name)
        href = f'{BASE}/tags/{slug}/'
        size = 1 + 1.4 * len(items) / largest
        label = escape(f'{name}（{len(items)} 篇文章）', quote=True)
        cloud.append(f'<a id="{escape(name, quote=True)}" href="{href}" style="font-size:{size:.2f}rem" aria-label="{label}" title="{label}">{escape(name)}</a>')
        paginated_listing(out, Path('tags') / slug, f'标签 · {name}',
             f'<a href="{BASE}/tags/">全部标签</a><h1>标签：{escape(name)}</h1>',
             sorted(items, key=lambda post: post['date'], reverse=True))
    tag_body = '<nav class="tag-cloud" aria-label="文章标签">' + ''.join(cloud) + '</nav>' if cloud else '<p>暂无标签</p>'
    page(out, 'tags', '标签', '<h1>标签</h1>' + tag_body)
    categories = []
    for name, items in sorted(groups['categories'].items()):
        slug = term_slug(name)
        categories.append(f'<li><a id="{escape(name, quote=True)}" href="{BASE}/categories/{slug}/">{escape(name)}</a> <span class="meta">（{len(items)} 篇文章）</span></li>')
        paginated_listing(out, Path('categories') / slug, f'分类 · {name}',
             f'<a href="{BASE}/categories/">全部分类</a><h1>分类：{escape(name)}</h1>',
             sorted(items, key=lambda post: post['date'], reverse=True))
    category_body = '<ul>' + ''.join(categories) + '</ul>' if categories else '<p>暂无分类</p>'
    page(out, 'categories', '分类', '<h1>分类</h1>' + category_body)
    paginated_listing(out, 'archive', '归档', '<h1>归档</h1>', posts, archive_listing)
    page(out, 'search', '搜索', f'<h1>搜索</h1><label>搜索标题和正文<br><input type="search"></label><p id="status" role="status"></p><ul id="results" class="post-list" data-page-size="{PAGE_SIZE}"></ul><nav id="search-pagination" class="pagination" aria-label="文章分页"></nav><template id="search-posts">{listing(posts)}</template><script src="{BASE}/assets/search.js"></script>')
    (out / 'search.json').write_text(json.dumps(posts, ensure_ascii=False))


if __name__ == '__main__':
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent) as directory:
        temp = Path(directory)
        build(temp / 'site', temp)
        output = OUTPUT
        if output.exists():
            shutil.rmtree(output)
        (temp / 'site').rename(output)
