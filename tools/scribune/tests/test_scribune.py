"""Exercise upload against real Git repositories without contacting GitHub."""
import os
import importlib.util
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENTRY = [os.environ['SCRIBUNE_BINARY']] if os.environ.get('SCRIBUNE_BINARY') else [sys.executable, str(ROOT / 'scribune.py')]


class UploadTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.repo = self.root / 'author'
        self.remote = self.root / 'remote.git'
        self.env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
        self.run_git('init', '--bare', str(self.remote), cwd=self.root)
        self.run_git('init', '-b', 'main', str(self.repo), cwd=self.root)
        self.run_git('config', 'user.name', 'Scribune Test')
        self.run_git('config', 'user.email', 'scribune@example.invalid')
        self.run_git('remote', 'add', 'origin', str(self.remote))
        self.write('posts/first/index.md', 'first article')
        self.write('posts/deleted/index.md', 'old article')
        self.write('.gitignore', '*.tmp\n')
        self.run_git('add', '.')
        self.run_git('commit', '-m', 'Initial content')
        self.run_git('push', '-u', 'origin', 'main')
        self.first = self.run_git('rev-parse', 'HEAD')

    def run_git(self, *args, cwd=None):
        return subprocess.check_output(['git', '-C', str(cwd or self.repo), *args], env=self.env, text=True, stderr=subprocess.DEVNULL).strip()

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def upload(self, cwd=None, args=(), success=True):
        result = subprocess.run(ENTRY + ['upload', *args], cwd=cwd or self.repo,
                                env=self.env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def remote_head(self, branch='main'):
        return self.run_git('rev-parse', f'refs/heads/{branch}', cwd=self.remote)

    def test_add_update_delete_from_subdirectory(self):
        self.write('posts/first/index.md', 'edited article')
        self.run_git('add', 'posts/first/index.md')
        self.write('posts/new/index.md', 'new article')
        self.write('posts/new/配 图.png', 'image')
        (self.repo / 'posts/deleted/index.md').unlink()
        self.write('ignored.tmp', 'ignored')
        output = self.upload(cwd=self.repo / 'posts/first')
        self.assertIn('Upload content: add 2, update 1, delete 1', output)
        self.assertEqual(self.remote_head(), self.run_git('rev-parse', 'HEAD'))
        self.assertEqual(self.run_git('status', '--porcelain'), '')
        files = self.run_git('ls-tree', '-r', '--name-only', 'refs/heads/main', cwd=self.remote)
        self.assertIn('posts/new/index.md', files)
        self.assertNotIn('ignored.tmp', files)
        self.assertNotIn('posts/deleted/index.md', files)
        message = self.run_git('log', '-1', '--format=%B')
        self.assertIn('A "posts/new/配 图.png"', message)
        self.assertIn('D "posts/deleted/index.md"', message)

    def test_detailed_article_changes_times_and_binary_asset(self):
        self.write('posts/first/index.md', '---\ntitle: "边界条件"\n---\n旧边界条件。\n')
        self.run_git('commit', '-am', 'Article baseline')
        self.run_git('push', 'origin', 'main')
        edited = self.write('posts/first/index.md', '---\ntitle: "边界条件"\n---\n新边界条件：处理空数组。\n')
        timestamp = 1700000000
        os.utime(edited, (timestamp, timestamp))
        self.write('posts/new/index.md', "---\ntitle: '新增文章'\ndate: 2020-01-01\n---\n新增正文内容。\n")
        (self.repo / 'posts/deleted/index.md').unlink()
        image = self.repo / 'posts/new/figure.png'
        image.write_bytes(b'\x00\xff\x01')
        self.upload()
        message = self.run_git('log', '-1', '--format=%B')
        self.assertIn('文章：边界条件', message)
        self.assertIn('文章：新增文章', message)
        self.assertIn('    - 旧边界条件。', message)
        self.assertIn('    + 新边界条件：处理空数组。', message)
        self.assertIn('    + 新增正文内容。', message)
        self.assertNotIn('    + date:', message)
        self.assertIn('(+1/-1 行)', message)
        self.assertIn('二进制文件', message)
        self.assertIn('文件修改时间：不适用（本次删除）', message)
        commit_time = next(line.split('：', 1)[1] for line in message.splitlines() if line.startswith('提交时间：'))
        self.assertIsNotNone(datetime.fromisoformat(commit_time).utcoffset())
        section = message.split('M "posts/first/index.md"', 1)[1]
        modified_time = section.split('文件修改时间：', 1)[1].splitlines()[0]
        self.assertEqual(datetime.fromisoformat(modified_time).timestamp(), timestamp)

    def test_description_uses_staged_article_and_bounds_excerpts(self):
        self.write('posts/first/index.md', '---\ntitle: "暂存文章"\n---\n原始正文')
        self.run_git('commit', '-am', 'Article baseline')
        self.write('posts/first/index.md', '---\ntitle: "暂存文章"\n---\n' + '\n'.join('暂存正文' + str(i) + 'x' * 300 for i in range(10)))
        self.run_git('add', '.')
        self.write('posts/first/index.md', '---\ntitle: "尚未暂存的标题"\n---\n尚未暂存的正文')
        spec = importlib.util.spec_from_file_location('scribune', ROOT / 'scribune.py')
        scribune = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scribune)
        message = scribune.commit_message(self.repo)
        self.assertIn('文章：暂存文章', message)
        self.assertNotIn('尚未暂存', message)
        additions = [line for line in message.splitlines() if line.startswith('    + ')]
        self.assertEqual(len(additions), 3)
        self.assertTrue(all(len(line) <= 187 for line in additions))
        self.assertTrue(all(line.endswith('…') for line in additions))

    def test_empty_repeat_and_existing_unpushed_commit(self):
        self.upload()
        self.assertEqual(self.run_git('rev-parse', 'HEAD'), self.first)
        self.write('posts/first/index.md', 'local commit')
        self.run_git('commit', '-am', 'Already committed')
        head = self.run_git('rev-parse', 'HEAD')
        self.upload()
        self.upload()
        self.assertEqual(self.remote_head(), head)
        self.assertEqual(self.run_git('rev-list', '--count', 'HEAD'), '2')

    def test_configured_remote_and_different_upstream_branch(self):
        self.run_git('remote', 'rename', 'origin', 'github')
        self.run_git('push', 'github', 'HEAD:refs/heads/articles')
        self.run_git('branch', '--set-upstream-to=github/articles')
        self.write('posts/first/index.md', 'configured destination')
        self.upload(cwd=self.root, args=('--repo', str(self.repo)))
        self.assertEqual(self.remote_head('articles'), self.run_git('rev-parse', 'HEAD'))
        self.assertEqual(self.remote_head('main'), self.first)

    def test_first_push_establishes_upstream(self):
        self.run_git('checkout', '-b', 'new-content')
        self.write('posts/new/index.md', 'first branch upload')
        self.upload()
        self.assertEqual(self.remote_head('new-content'), self.run_git('rev-parse', 'HEAD'))
        self.assertEqual(self.run_git('rev-parse', '--abbrev-ref', '@{upstream}'), 'origin/new-content')

    def test_initial_repository_without_commit(self):
        empty = self.root / 'initial'
        self.run_git('init', '-b', 'fresh', str(empty), cwd=self.root)
        self.run_git('config', 'user.name', 'Test', cwd=empty)
        self.run_git('config', 'user.email', 'test@example.invalid', cwd=empty)
        self.run_git('remote', 'add', 'origin', str(self.remote), cwd=empty)
        self.assertIn('没有可上传', self.upload(cwd=empty))
        (empty / 'first.md').write_text('initial')
        self.upload(cwd=empty)
        self.assertEqual(self.remote_head('fresh'), self.run_git('rev-parse', 'HEAD', cwd=empty))

    def test_missing_remote_fails_before_staging(self):
        self.run_git('remote', 'remove', 'origin')
        self.write('posts/new/index.md', 'must remain untracked')
        self.upload(success=False)
        self.assertEqual(self.run_git('diff', '--cached', '--name-only'), '')
        self.assertEqual(self.run_git('rev-parse', 'HEAD'), self.first)

    def test_detached_head_and_in_progress_merge_fail_before_staging(self):
        self.write('posts/new/index.md', 'untracked')
        self.run_git('checkout', '--detach')
        self.assertIn('detached HEAD', self.upload(success=False))
        self.run_git('checkout', 'main')
        (self.repo / '.git/MERGE_HEAD').write_text(self.first + '\n')
        self.assertIn('合并', self.upload(success=False))
        self.assertEqual(self.run_git('diff', '--cached', '--name-only'), '')
        self.assertEqual(self.run_git('rev-parse', 'HEAD'), self.first)

    def test_push_rejected_preserves_commit_and_retries_without_extra_commit(self):
        hook = self.remote / 'hooks/pre-receive'
        hook.write_text('#!/bin/sh\nexit 1\n')
        hook.chmod(0o755)
        self.write('posts/first/index.md', 'will retry')
        self.assertIn('本地提交', self.upload(success=False))
        local = self.run_git('rev-parse', 'HEAD')
        self.assertNotEqual(local, self.first)
        self.assertEqual(self.remote_head(), self.first)
        hook.unlink()
        self.upload()
        self.assertEqual(self.remote_head(), local)
        self.assertEqual(self.run_git('rev-list', '--count', 'HEAD'), '2')

    def test_remote_ahead_is_not_overwritten(self):
        other = self.root / 'other'
        self.run_git('clone', str(self.remote), str(other), cwd=self.root)
        self.run_git('checkout', 'main', cwd=other)
        self.run_git('config', 'user.name', 'Other', cwd=other)
        self.run_git('config', 'user.email', 'other@example.invalid', cwd=other)
        (other / 'remote-only.md').write_text('remote work')
        self.run_git('add', '.', cwd=other)
        self.run_git('commit', '-m', 'Remote work', cwd=other)
        self.run_git('push', 'origin', 'main', cwd=other)
        remote = self.remote_head()
        self.write('local-only.md', 'local work')
        self.upload(success=False)
        self.assertEqual(self.remote_head(), remote)
        self.assertNotEqual(self.run_git('rev-parse', 'HEAD'), self.first)

    def test_commit_hook_failure_does_not_push(self):
        hook = self.repo / '.git/hooks/pre-commit'
        hook.write_text('#!/bin/sh\necho rejected-by-hook >&2\nexit 1\n')
        hook.chmod(0o755)
        self.write('posts/first/index.md', 'hook rejects')
        self.assertIn('rejected-by-hook', self.upload(success=False))
        self.assertEqual(self.remote_head(), self.first)
        self.assertEqual(self.run_git('rev-parse', 'HEAD'), self.first)

    def test_non_repository(self):
        self.upload(cwd=self.root, success=False)


if __name__ == '__main__':
    unittest.main()
