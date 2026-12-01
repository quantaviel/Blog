"""Exercise publication against local Git repositories without SSH or a web server."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "generator"
PUBLISH = Path(__file__).resolve().parents[1] / "publish.py"


class PublicationTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.seed = self.root / "author"
        shutil.copytree(ROOT / "templates" / "content", self.seed)
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Test Author")
        self.git("config", "user.email", "test@example.org")
        self.article = self.seed / "posts" / "welcome" / "index.md"
        self.article.write_text("---\ntitle: 自动日期\n---\n\n正文。", encoding="utf-8")
        old = self.seed / "posts" / "old"
        old.mkdir()
        (old / "index.md").write_text(
            "---\ntitle: 旧文章\ndate: 2020-02-03\n---\n\n保留日期。",
            encoding="utf-8",
        )
        self.first = self.commit("First articles", "2024-12-31T18:00:00+00:00")
        self.remote = self.root / "remote.git"
        subprocess.run(["git", "clone", "--bare", str(self.seed), str(self.remote)],
                       check=True, capture_output=True)
        self.git("remote", "add", "origin", str(self.remote))
        self.assets = self.root / "assets"
        self.assets.mkdir()
        (self.assets / "logo.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
        self.site = self.root / "site.json"
        config = json.loads((ROOT / "examples" / "site.json").read_text())
        config.update(title="测试博客", favicon="logo.svg")
        self.site.write_text(json.dumps(config), encoding="utf-8")
        self.state = self.root / "state"
        self.config = dict(
            content_repo=str(self.remote), branch="main", generator_dir=str(ROOT),
            state_dir=str(self.state), site_config=str(self.site),
            assets_dir=str(self.assets), ssh_key=str(self.root / "unused-key"),
            known_hosts=str(self.root / "unused-hosts"),
        )
        self.config_path = self.root / "deploy.json"

    def git(self, *args, env=None):
        return subprocess.check_output(["git", *args], cwd=self.seed,
                                       env=env, text=True, stderr=subprocess.DEVNULL).strip()

    def commit(self, message, timestamp="2026-11-28T00:00:00+00:00"):
        self.git("add", ".")
        env = dict(os.environ, GIT_AUTHOR_DATE=timestamp, GIT_COMMITTER_DATE=timestamp)
        self.git("commit", "-m", message, env=env)
        return self.git("rev-parse", "HEAD")

    def start_publish(self, commit):
        self.config_path.write_text(json.dumps(self.config), encoding="utf-8")
        env = dict(os.environ)
        env.pop("SSH_ORIGINAL_COMMAND", None)
        return subprocess.Popen(
            [sys.executable, str(PUBLISH),
             str(self.config_path), "--commit", commit],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, umask=0o077,
        )

    def publish(self, commit, success=True):
        process = self.start_publish(commit)
        stdout, stderr = process.communicate(timeout=60)
        self.assertEqual(process.returncode == 0, success, stdout + stderr)
        return stdout

    def dates(self):
        data = json.loads((self.state / "current" / "search.json").read_text())
        return {post["title"]: post["date"] for post in data}

    def test_update_failure_retry_and_dates(self):
        self.publish(self.first)
        original = (self.state / "current").resolve()
        self.assertEqual(self.dates(), {"自动日期": "2025-01-01", "旧文章": "2020-02-03"})
        self.assertEqual((original.parent / "commit").read_text(), self.first + "\n")
        self.assertIn("测试博客", (original / "index.html").read_text())
        for path in (self.state, self.state / "releases", original.parent, original):
            self.assertEqual(path.stat().st_mode & 0o777, 0o755)
        self.assertEqual((original / "assets" / "logo.svg").read_bytes(),
                         (self.assets / "logo.svg").read_bytes())

        self.article.write_text("---\ntitle: 自动日期\ndate: invalid\n---\n错误日期。",
                                encoding="utf-8")
        bad = self.commit("Invalid article")
        self.git("push", "origin", "main")
        self.publish(bad, success=False)
        self.assertEqual((self.state / "current").resolve(), original)
        self.assertEqual(len(list((self.state / "releases").iterdir())), 1)

        self.article.write_text("---\ntitle: 自动日期\n---\n修改后的正文。", encoding="utf-8")
        fixed = self.commit("Fix article")
        self.git("push", "origin", "main")
        self.publish(bad)  # An obsolete retry must leave the live site untouched.
        self.assertEqual((self.state / "current").resolve(), original)
        self.publish(fixed)
        self.assertEqual(self.dates()["自动日期"], "2025-01-01")
        self.assertIn("修改后的正文", (self.state / "current" / "posts" /
                                      "welcome" / "index.html").read_text())
        self.assertFalse(list(self.state.glob("checkout-*")))

    def test_theme_switch_and_invalid_selection(self):
        self.publish(self.first)
        original = (self.state / "current").resolve()
        routes = {p.relative_to(original) for p in original.rglob("index.html")}
        config = json.loads(self.site.read_text())
        config["theme"] = "journal"
        self.site.write_text(json.dumps(config))
        self.publish(self.first)
        current = (self.state / "current").resolve()
        self.assertNotEqual(current, original)
        self.assertEqual({p.relative_to(current) for p in current.rglob("index.html")}, routes)
        self.assertIn('data-theme="journal"', (current / "index.html").read_text())
        self.assertEqual((current / "search.json").read_bytes(), (original / "search.json").read_bytes())
        config["theme"] = "missing"
        self.site.write_text(json.dumps(config))
        self.publish(self.first, success=False)
        self.assertEqual((self.state / "current").resolve(), current)

    def test_concurrent_requests(self):
        first = self.start_publish(self.first)
        second = self.start_publish(self.first)
        for process in (first, second):
            stdout, stderr = process.communicate(timeout=60)
            self.assertEqual(process.returncode, 0, stdout + stderr)
        self.assertEqual(self.dates()["自动日期"], "2025-01-01")
        self.assertFalse(list(self.state.glob(".current-*")))
        self.assertFalse(list(self.state.glob("checkout-*")))

    def test_new_push_during_build_skips_activation(self):
        self.publish(self.first)
        original = (self.state / "current").resolve()
        self.article.write_text(self.article.read_text() + "\n新正文。", encoding="utf-8")
        requested = self.commit("Requested update")
        self.git("push", "origin", "main")
        wrapper = self.root / "generator"
        wrapper.mkdir()
        (wrapper / "build.py").write_text(
            "import subprocess, sys\n"
            f"subprocess.run([sys.executable, {str(ROOT / 'build.py')!r}], check=True)\n"
            f"subprocess.run(['git', '-C', {str(self.seed)!r}, 'commit', "
            "'--allow-empty', '-m', 'Newer push'], check=True)\n"
            f"subprocess.run(['git', '-C', {str(self.seed)!r}, 'push', "
            "'origin', 'main'], check=True)\n", encoding="utf-8",
        )
        self.config["generator_dir"] = str(wrapper)
        self.publish(requested)
        self.assertEqual((self.state / "current").resolve(), original)
        self.assertEqual(len(list((self.state / "releases").iterdir())), 1)

    def test_reject_command_instead_of_sha(self):
        self.publish("main; echo invalid", success=False)
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
