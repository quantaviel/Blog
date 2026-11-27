"""Verify the bundled renderer and its generated formula markup."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Formulas(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "span" and "math" in attrs.get("class", "").split():
            self.current = {
                "tex": "",
                "display": "display" in attrs.get("class", "").split(),
            }

    def handle_data(self, text):
        if self.current is not None:
            self.current["tex"] += text

    def handle_endtag(self, tag):
        if tag == "span" and self.current is not None:
            self.items.append(self.current)
            self.current = None


class MathTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "验证浏览器渲染库需要 Node.js")
    def test_roots_tags_and_cases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            post = root / "content" / "posts" / "math"
            post.mkdir(parents=True)
            (post / "index.md").write_text(
                "---\ntitle: 数学测试\ndate: 2020-01-01\n---\n\n"
                + r"行内 $O(m\sqrt{n})$。" + "\n\n"
                + "$$\n" + r"\sqrt{\frac{a}{b}} \tag{1}" + "\n$$\n\n"
                + "$$\n" + r"\begin{aligned}f(x)&=\begin{cases}1&x>0\\0&x\le0\end{cases}\end{aligned}"
                + "\n$$\n\n$$\n" + r"\begin{align}x&=1\\y&=2\end{align}" + "\n$$\n", encoding="utf-8",
            )
            env = dict(os.environ, BLOG_CONTENT_DIR=str(root / "content"),
                       BLOG_OUTPUT_DIR=str(root / "output"), BLOG_BASE_PATH="/journal")
            env.pop("BLOG_CONFIG", None)
            env.pop("BLOG_ASSETS_DIR", None)
            subprocess.run([sys.executable, str(ROOT / "build.py")], env=env,
                           check=True, capture_output=True)
            html = (root / "output" / "posts" / "math" / "index.html").read_text()
            self.assertIn('/journal/assets/vendor/katex/katex.min.js', html)
            self.assertIn('/journal/assets/math.js', html)
            self.assertIn('/journal/assets/vendor/katex/katex.min.css', html)
            formulas = Formulas()
            formulas.feed(html)
            self.assertEqual(len(formulas.items), 4)
            script = r"""
const katex = require(process.argv[1]);
const formulas = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const rendered = formulas.map(f => katex.renderToString(f.tex, {
  displayMode: f.display, throwOnError: true, trust: false, strict: 'ignore'
}));
if (!/class="[^"]*\bsqrt\b[^"]*"/.test(rendered[0])) throw Error('Missing radical');
if (rendered[0].includes('class="katex-tag"')) throw Error('Unexpected automatic tag');
if (!rendered[1].includes('class="katex-tag"')) throw Error('Missing manual tag');
if (rendered[3].includes('class="katex-tag"')) throw Error('Unexpected align numbering');
if (rendered.some(html => html.includes('katex-error'))) throw Error('Invalid math');
"""
            result = subprocess.run(
                ["node", "-e", script, str(ROOT / "assets/vendor/katex/katex.min.js")],
                input=json.dumps(formulas.items), text=True, capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((root / "output/assets/vendor/katex/fonts/KaTeX_Main-Regular.woff2").is_file())


if __name__ == "__main__":
    unittest.main()
