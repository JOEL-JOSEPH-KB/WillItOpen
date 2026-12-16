import io
import json
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from willitopen.scan import scan
from willitopen.__main__ import page


def archive(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


def codes(files):
    return {i["code"] for i in scan(archive(files))["issues"]}


class Portability(unittest.TestCase):
    def test_portable(self):
        self.assertEqual(codes({
            "demo/main.py": 'import os, yaml\nfrom helper import f\nopen("data.csv")',
            "demo/helper.py": "def f(): pass", "demo/data.csv": "1",
            "demo/requirements.txt": "PyYAML>=6.0",
            "demo/index.html": '<a href="data.csv?download#top">ok</a>',
        }), set())

    def test_missing_and_absolute(self):
        self.assertEqual(codes({
            "main.py": 'import pandas as pd\npd.read_csv(r"C:\\demo\\input.csv")\nopen("missing")',
            "data/input.csv": "",
        }), {"dependency", "absolute", "missing"})

    def test_skip_generated_outputs(self):
        self.assertFalse(codes({"main.py": 'open("result.csv","w")\nopen("log", mode="a")'}))

    def test_pathlib(self):
        self.assertEqual(codes({"a.py": 'from pathlib import Path\nPath("ok").read_text()\nPath("result").open("x")', "ok": ""}), set())
        self.assertEqual(codes({"a.py": 'from pathlib import Path\nPath("missing").read_bytes()'}), {"missing"})

    def test_windows_and_links(self):
        link = zipfile.ZipInfo("shortcut")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.assertEqual(codes({"../bad": "", "aux.txt": "", "Test/a": "",
                                "test/b": "", link: "../secret", ".env": ""}),
                         {"unsafe-path", "windows-name", "collision", "link", "private-file"})

    def test_references(self):
        self.assertEqual(codes({
            "README.md": "[item](./Data.csv) [web](https://example.org)",
            "data.csv": "", "style.css": "a{background:url('missing.png')}",
            "analysis/run.py": 'open("data.csv")',
            "index.html": '<img src="../outside.png">',
        }), {"case", "missing", "cwd", "outside"})

    def test_percent_encoded_local_markdown_links(self):
        for suffix in ("", "?download=1#section"):
            with self.subTest(suffix=suffix):
                files = {"README.md": f"[data](data/my%20file.csv{suffix})",
                         "data/my file.csv": "value\n1\n"}
                self.assertEqual(codes(files), set())
                del files["data/my file.csv"]
                self.assertEqual(codes(files), {"missing"})

    def test_notebook(self):
        notebook = {"cells": [{"cell_type": "code", "source": ["%matplotlib inline\n",
                     "import sklearn\n", "open('absent.csv')"]}]}
        self.assertEqual(codes({"model.ipynb": json.dumps(notebook),
                                "pyproject.toml": '[project]\ndependencies=["scikit-learn"]'}),
                         {"missing"})

    def test_unreadable(self):
        self.assertEqual(codes({"broken.py": "(", "notes.md": b"\xff",
                                "long.py": "x" * 2000001, "a.ipynb": "{}"}),
                         {"skipped", "parse", "unreadable"})

    def test_html_report_escapes_data(self):
        html = page(scan(archive({"notes.md": "[bad](</script><img>)"})))
        self.assertNotIn("</script><img>", html)
        self.assertNotIn("</script><img>", page({"text": "</script><img>"}))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "file.py").write_text("import fictional_missing_lib")
            args = [sys.executable, "-m", "willitopen", d, "--json"]
            result = subprocess.run(args, capture_output=True, check=True)
            self.assertEqual(json.loads(result.stdout)["issues"][0]["code"], "dependency")
            self.assertEqual(subprocess.run(args + ["--strict"], capture_output=True).returncode, 1)
            (root / "file.py").write_text("open('absent.txt')")
            self.assertEqual(subprocess.run(args, capture_output=True).returncode, 1)
