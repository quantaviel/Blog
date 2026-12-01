"""Generate and publish a content-repository revision on a Linux server."""
import argparse
import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def run(*command, cwd=None, env=None):
    return subprocess.check_output(command, cwd=cwd, env=env, text=True).strip()


def publish(config_path, commit):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("发布参数必须是完整的 Git 提交 SHA")

    config = json.loads(config_path.read_text(encoding="utf-8"))
    state = Path(config["state_dir"]).resolve()
    generator = Path(config["generator_dir"]).resolve()
    site = Path(config["site_config"]).resolve()
    branch = config.get("branch", "main")
    run("git", "check-ref-format", "--branch", branch)
    for path in (generator / "build.py", site):
        if not path.is_file():
            raise ValueError(f"缺少配置或生成器文件：{path}")

    state.mkdir(parents=True, exist_ok=True)
    state.chmod(0o755)
    releases = state / "releases"
    releases.mkdir(exist_ok=True)
    releases.chmod(0o755)
    env = dict(os.environ)
    # Use the server's dedicated, read-only repository key.
    env["GIT_SSH_COMMAND"] = shlex.join([
        "ssh", "-i", config["ssh_key"], "-o", "IdentitiesOnly=yes",
        "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
        "-o", "StrictHostKeyChecking=yes",
        "-o", f"UserKnownHostsFile={config['known_hosts']}",
    ])
    with (state / "publish.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        repository = state / "content.git"
        if not repository.exists():
            # Rename only a complete clone so interrupted clones can be retried.
            with tempfile.TemporaryDirectory(dir=state) as directory:
                clone = Path(directory) / "content.git"
                run("git", "clone", "--bare", "--", config["content_repo"],
                    str(clone), env=env)
                clone.rename(repository)
            repository.chmod(0o700)
        if run("git", "rev-parse", "--is-shallow-repository", cwd=repository) != "false":
            raise ValueError("服务器内容仓库必须保留完整历史")

        def current_remote_commit():
            reference = f"refs/remotes/origin/{branch}"
            run("git", "fetch", "origin", f"+refs/heads/{branch}:{reference}",
                cwd=repository, env=env)
            return run("git", "rev-parse", reference, cwd=repository)

        if commit != current_remote_commit():
            print("已跳过过期发布请求，等待当前分支的最新任务")
            return

        release = Path(tempfile.mkdtemp(prefix="release-", dir=releases))
        checkout = Path(tempfile.mkdtemp(prefix="checkout-", dir=state))
        pending = state / f".current-{release.name}"
        activated = False
        try:
            run("git", "worktree", "add", "--detach", str(checkout), commit,
                cwd=repository)
            build_env = dict(env)
            # Each build receives explicit paths, independently of the SSH shell.
            for name in ("BLOG_BASE_PATH", "BLOG_ASSETS_DIR"):
                build_env.pop(name, None)
            build_env.update(
                BLOG_CONTENT_DIR=str(checkout),
                BLOG_CONFIG=str(site),
                BLOG_OUTPUT_DIR=str(release / "site"),
            )
            if config.get("assets_dir"):
                build_env["BLOG_ASSETS_DIR"] = str(Path(config["assets_dir"]).resolve())
            subprocess.run([sys.executable, str(generator / "build.py")],
                           env=build_env, check=True)
            if not (release / "site" / "index.html").is_file():
                raise ValueError("构建产物缺少首页")
            if commit != current_remote_commit():
                print("构建期间出现新提交，已跳过本次切换")
                return
            for path in [release, *release.rglob("*")]:
                path.chmod(0o755 if path.is_dir() else 0o644)
            # Store the deployed revision inside the release for atomic tracking.
            (release / "commit").write_text(commit + "\n", encoding="utf-8")
            pending.symlink_to(release / "site", target_is_directory=True)
            os.replace(pending, state / "current")
            activated = True
            print(f"已发布 {commit}")
        finally:
            pending.unlink(missing_ok=True)
            try:
                run("git", "worktree", "remove", "--force", str(checkout), cwd=repository)
            except subprocess.CalledProcessError:
                shutil.rmtree(checkout, ignore_errors=True)
                run("git", "worktree", "prune", cwd=repository)
            if not activated:
                shutil.rmtree(release)


def main():
    parser = argparse.ArgumentParser(description="从独立内容仓库构建并原子发布博客")
    parser.add_argument("config", type=Path, help="服务器部署 JSON 配置")
    parser.add_argument("--commit", help="手动发布的完整提交 SHA")
    args = parser.parse_args()
    commit = os.environ.get("SSH_ORIGINAL_COMMAND") or args.commit or ""
    publish(args.config.resolve(), commit)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"发布失败：{error}", file=sys.stderr)
        sys.exit(1)
