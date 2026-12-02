"""Scribune: create articles and upload changes using the repository's Git settings."""
import argparse
import contextlib
import json
import re
from datetime import datetime
from pathlib import Path
import subprocess
import sys

VERSION = '0.5.0'


class GitError(Exception):
    pass


def git(repo, *args, allowed=(0,), input_text=None):
    result = subprocess.run(
        ['git', '-C', str(repo), *args], capture_output=True, text=True, input=input_text,
    )
    if result.returncode not in allowed:
        raise GitError(result.stderr.strip() or result.stdout.strip() or
                       f'git {args[0]} 失败（退出码 {result.returncode}）')
    return result


def setting(repo, name):
    result = git(repo, 'config', '--get', name, allowed=(0, 1))
    return result.stdout.strip() if result.returncode == 0 else None


def article_details(text, path):
    """Read the blog's single-line title and separate front matter from content."""
    lines = text.splitlines()
    title = path
    if lines and lines[0] == '---':
        end = next((i for i in range(1, len(lines)) if lines[i] in ('---', '...')), None)
        if end is not None:
            for line in lines[1:end]:
                if line.startswith('title:'):
                    title = line[6:].strip()
                    if title.startswith('"'):
                        try:
                            title = json.loads(title)
                        except ValueError:
                            title = title.strip('"')
                    elif title.startswith("'") and title.endswith("'"):
                        title = title[1:-1].replace("''", "'")
                    break
            lines = lines[end + 1:]
    if title == path:
        title = next((line[2:].strip() for line in lines if line.startswith('# ')), path)
    return ' '.join(str(title).split()), lines


def excerpts(lines, prefix):
    result = []
    for line in lines:
        text = ' '.join(line.split())
        if text:
            result.append(f'    {prefix} {text[:180]}' + ('…' if len(text) > 180 else ''))
        if len(result) == 3:
            break
    return result


def commit_message(repo):
    # Read staged content so the description matches what Git will commit.
    options = ('--cached', '--no-renames', '--no-ext-diff', '--no-textconv')
    fields = git(repo, 'diff', *options, '--name-status', '-z').stdout.split('\0')
    changes = list(zip(fields[0:-1:2], fields[1:-1:2]))
    stats = {}
    for record in git(repo, 'diff', *options, '--numstat', '-z').stdout.split('\0'):
        if record:
            added, deleted, path = record.split('\t', 2)
            stats[path] = (added, deleted)
    counts = {'A': 0, 'M': 0, 'D': 0}
    for status, _ in changes:
        counts[status if status in ('A', 'D') else 'M'] += 1
    summary = ', '.join(f'{label} {counts[status]}' for status, label in
                        [('A', 'add'), ('M', 'update'), ('D', 'delete')] if counts[status])
    body = [f'Upload content: {summary}', '',
            f'提交时间：{datetime.now().astimezone().isoformat(timespec="seconds")}',
            f'变更文件：{len(changes)} 个', '']
    for status, path in changes:
        added, deleted = stats[path]
        binary = added == '-'
        detail = '二进制文件' if binary else f'+{added}/-{deleted} 行'
        body.append(f'{status} {json.dumps(path, ensure_ascii=False)} ({detail})')
        if status != 'D':
            try:
                modified = datetime.fromtimestamp((repo / path).lstat().st_mtime).astimezone()
                body.append(f'  文件修改时间：{modified.isoformat(timespec="seconds")}')
            except FileNotFoundError:
                body.append('  文件修改时间：文件已移动或删除，未记录')
        else:
            body.append('  文件修改时间：不适用（本次删除）')
        if not binary and path.lower().endswith(('.md', '.markdown')):
            revision = f'HEAD:{path}' if status == 'D' else f':{path}'
            text = git(repo, 'show', revision).stdout
            title, content = article_details(text, path)
            body.append(f'  文章：{title}')
            if status in ('A', 'D'):
                snippets = excerpts(content, '+' if status == 'A' else '-')
            else:
                patch = git(repo, 'diff', *options, '--no-color', '--unified=0', '--', path).stdout
                removed, inserted = [], []
                in_hunk = False
                for line in patch.splitlines():
                    if line.startswith('@@'):
                        in_hunk = True
                    elif in_hunk and line.startswith('-'):
                        removed.append(line[1:])
                    elif in_hunk and line.startswith('+'):
                        inserted.append(line[1:])
                snippets = excerpts(removed, '-') + excerpts(inserted, '+')
            if snippets:
                body.append('  内容差异节选（新增、删除各最多 3 行，每行最多 180 字）：')
                body.extend(snippets)
        body.append('')
    return '\n'.join(body).rstrip()


def new_article(directory, slug, title, notify=None):
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug) or len(slug) > 80:
        raise GitError('文章目录名须为小写字母、数字及单个连字符，长度不超过 80 字符')
    if slug in {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1, 10)),
                *(f'lpt{i}' for i in range(1, 10))}:
        raise GitError('文章目录名不能使用系统保留名称')
    title = title.strip()
    if not title or len(title) > 200 or any(ord(c) < 32 or c in '\x7f\u2028\u2029' for c in title):
        raise GitError('文章标题须为非空单行文本，长度不超过 200 字符')
    repo = Path(git(directory, 'rev-parse', '--show-toplevel').stdout.strip()).resolve()
    posts = repo / 'posts'
    if posts.is_symlink():
        raise GitError('posts 目录不能是符号链接')
    posts.mkdir(exist_ok=True)
    folder = posts / slug
    try:
        folder.mkdir()
    except FileExistsError as error:
        raise GitError(f'文章目录已存在，未覆盖：{folder}') from error
    created = datetime.now().astimezone().date().isoformat()
    article = folder / 'index.md'
    content = (f'---\ntitle: {json.dumps(title, ensure_ascii=False)}\n'
               f'date: {created}\ntags: []\ncategories: ""\ndescription: ""\n---\n\n')
    try:
        with article.open('x', encoding='utf-8') as file:
            file.write(content)
    except OSError:
        # Remove only the empty directory created by this invocation.
        try:
            folder.rmdir()
        except OSError:
            pass
        raise
    if notify:
        notify(dict(event='created', path=str(article), title=title, slug=slug, date=created))
    print(f'已创建文章：{article}')


def upload(directory, notify=None):
    def event(kind, **data):
        if notify:
            notify(dict(event=kind, **data))

    repo = Path(git(directory, 'rev-parse', '--show-toplevel').stdout.strip())
    branch_result = git(repo, 'symbolic-ref', '--quiet', '--short', 'HEAD', allowed=(0, 1))
    if branch_result.returncode:
        raise GitError('当前处于 detached HEAD，请先切换到要上传的分支')
    branch = branch_result.stdout.strip()
    for name in ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD',
                 'rebase-merge', 'rebase-apply', 'sequencer'):
        path = Path(git(repo, 'rev-parse', '--git-path', name).stdout.strip())
        if not path.is_absolute():
            path = repo / path
        if path.exists():
            raise GitError('仓库正在合并、变基或拣选提交，请先完成或取消该操作')
    if git(repo, 'ls-files', '--unmerged', '-z').stdout:
        raise GitError('仓库存在未解决的冲突，请先解决冲突')

    remote = setting(repo, f'branch.{branch}.remote') or 'origin'
    target = setting(repo, f'branch.{branch}.merge') or f'refs/heads/{branch}'
    if remote == '.' or not target.startswith('refs/heads/'):
        raise GitError('请为当前分支配置远端仓库和目标分支')
    git(repo, 'remote', 'get-url', '--push', remote)
    # Fail before staging if the author/committer identity is unavailable.
    if git(repo, 'status', '--porcelain', '-z').stdout:
        git(repo, 'var', 'GIT_AUTHOR_IDENT')
        git(repo, 'var', 'GIT_COMMITTER_IDENT')
    git(repo, 'add', '--all', '--', '.')
    changed = git(repo, 'diff', '--cached', '--quiet', '--exit-code', allowed=(0, 1)).returncode == 1
    if changed:
        message = commit_message(repo)
        event('message', message=message)
        git(repo, 'commit', '--file', '-', input_text=message)
        event('committed')
        print(message.splitlines()[0], flush=True)
    elif git(repo, 'rev-parse', '--verify', 'HEAD', allowed=(0, 128)).returncode:
        event('empty')
        print('没有可上传的内容')
        return
    else:
        print('没有新修改，检查并推送已有提交', flush=True)
    sha = git(repo, 'rev-parse', 'HEAD').stdout.strip()
    try:
        git(repo, 'push', '--set-upstream', remote, f'HEAD:{target}')
    except GitError as error:
        raise GitError(f'推送失败，本地提交 {sha[:12]} 已保留；解决问题后重新运行 scribune upload。\n{error}') from error
    event('uploaded', sha=sha, remote=remote, branch=target.removeprefix('refs/heads/'))
    print(f'已上传 {sha[:12]} → {remote}/{target.removeprefix("refs/heads/")}')
    print('推送成功；后续部署由仓库的 GitHub Actions 执行。')


def main():
    parser = argparse.ArgumentParser(description='scribune — write, commit, push')
    parser.add_argument('--version', action='version', version=f'scribune {VERSION}')
    commands = parser.add_subparsers(dest='command', required=True)
    upload_parser = commands.add_parser('upload', help='自动暂存、生成提交消息并推送到远端')
    upload_parser.add_argument('--repo', type=Path, default=Path.cwd(), help='Git 工作区目录（默认当前目录）')
    upload_parser.add_argument('--json', action='store_true', help='输出供编辑器扩展使用的 JSON Lines 事件')
    new_parser = commands.add_parser('new', help='创建带标题和日期的 Markdown 文章')
    new_parser.add_argument('slug', help='文章目录名，例如 binary-search（决定文章网址）')
    new_parser.add_argument('--title', required=True, help='文章标题')
    new_parser.add_argument('--repo', type=Path, default=Path.cwd(), help='Git 工作区目录（默认当前目录）')
    new_parser.add_argument('--json', action='store_true', help='输出供编辑器扩展使用的 JSON Lines 事件')
    args = parser.parse_args()
    def execute(notify=None):
        repo = args.repo.expanduser().resolve()
        if args.command == 'new':
            new_article(repo, args.slug, args.title, notify=notify)
        else:
            upload(repo, notify=notify)
    if args.json:
        stream = sys.stdout
        def notify(event):
            print(json.dumps(event, ensure_ascii=False), file=stream, flush=True)
        with contextlib.redirect_stdout(sys.stderr):
            execute(notify)
    else:
        execute()


if __name__ == '__main__':
    try:
        main()
    except (OSError, GitError) as error:
        print(f'scribune: {error}', file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print('\nscribune: 已中断', file=sys.stderr)
        sys.exit(130)
