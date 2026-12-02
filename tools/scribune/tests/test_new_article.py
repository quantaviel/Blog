"""Create actual articles and validate repository, format and collision behavior."""
import json
import os
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT.parents[1] / "generator"
ENTRY = [os.environ['SCRIBUNE_BINARY']] if os.environ.get('SCRIBUNE_BINARY') else [sys.executable, str(ROOT / 'scribune.py')]


class NewArticleTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.repo = self.root / 'content'
        self.repo.mkdir()
        subprocess.run(['git', 'init', '-b', 'main', str(self.repo)], check=True, capture_output=True)

    def new(self, slug='test-article', title='测试文章', cwd=None, repo_arg=None, success=True):
        args = ENTRY + ['new', slug, '--title', title, '--json']
        if repo_arg:
            args += ['--repo', str(repo_arg)]
        result = subprocess.run(args, cwd=cwd or self.repo, text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result

    def test_creates_renderable_article_without_commit_or_remote(self):
        title = '中文标题: "引号" 与 \\ 路径'
        before = datetime.now().astimezone().date().isoformat()
        result = self.new(title=title)
        event = json.loads(result.stdout)
        after = datetime.now().astimezone().date().isoformat()
        article = self.repo / 'posts/test-article/index.md'
        self.assertEqual(event['path'], str(article))
        self.assertEqual(event['event'], 'created')
        self.assertEqual(event['title'], title)
        self.assertIn(event['date'], (before, after))
        source = article.read_text()
        self.assertEqual(json.loads(source.splitlines()[1][7:]), title)
        self.assertIn('categories: ""', source)
        self.assertIn('tags: []', source)
        self.assertEqual(subprocess.check_output(['git', 'diff', '--cached', '--name-only'], cwd=self.repo, text=True), '')
        self.assertNotEqual(subprocess.run(['git', 'rev-parse', '--verify', 'HEAD'], cwd=self.repo, capture_output=True).returncode, 0)
        # Real generator compatibility, including the current scalar category schema.
        env = dict(os.environ, BLOG_CONTENT_DIR=str(self.repo), BLOG_CONFIG=str(GENERATOR / 'examples/site.json'), BLOG_OUTPUT_DIR=str(self.root / 'site'))
        env.pop('BLOG_ASSETS_DIR', None)
        env.pop('BLOG_BASE_PATH', None)
        built = subprocess.run([sys.executable, str(GENERATOR / 'build.py')], env=env, text=True, capture_output=True, timeout=30)
        self.assertEqual(built.returncode, 0, built.stderr)
        posts = json.loads((self.root / 'site/search.json').read_text())
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]['date'], event['date'])

    def test_resolves_repo_from_nested_directory_and_explicit_path(self):
        nested = self.repo / 'notes/subdir'
        nested.mkdir(parents=True)
        first = json.loads(self.new('first', cwd=nested).stdout)
        second = json.loads(self.new('second', cwd=self.root, repo_arg=nested).stdout)
        self.assertEqual(Path(first['path']).parent, self.repo / 'posts/first')
        self.assertEqual(Path(second['path']).parent, self.repo / 'posts/second')

    def test_existing_article_is_not_overwritten(self):
        event = json.loads(self.new().stdout)
        article = Path(event['path'])
        article.write_text('Existing edited article')
        result = self.new(title='Different', success=False)
        self.assertIn('已存在', result.stderr)
        self.assertEqual(article.read_text(), 'Existing edited article')

    def test_rejects_invalid_names_and_titles_before_writing(self):
        for slug in ('../escape', '/absolute', 'UPPER', 'two words', 'two--dashes', 'con', 'com1', 'x' * 81):
            with self.subTest(slug=slug):
                self.new(slug, success=False)
        for title in ('   ', 'line\nbreak', 'x' * 201):
            with self.subTest(title=title):
                self.new(title=title, success=False)
        self.assertFalse((self.repo / 'posts').exists())

    def test_symlink_directory_does_not_write_outside_repository(self):
        target = self.root / 'elsewhere'
        target.mkdir()
        (self.repo / 'posts').symlink_to(target, target_is_directory=True)
        self.new(success=False)
        self.assertEqual(list(target.iterdir()), [])

    def test_non_repository_is_not_modified(self):
        self.new(cwd=self.root, success=False)
        self.assertFalse((self.root / 'posts').exists())


if __name__ == '__main__':
    unittest.main()
