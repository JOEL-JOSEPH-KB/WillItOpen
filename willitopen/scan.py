"""Static project inspection. Never extract an archive or execute a target."""
import ast
import io
import json
import os
import posixpath as pp
import re
import stat
import sys
import tomllib
import unicodedata
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

MAX_FILES = 10000
MAX_TEXT = 2_000_000
MAX_TOTAL = 32_000_000
IGNORE = {".git", ".venv", "__pycache__", "node_modules", ".pytest_cache"}
TEXT = {".py", ".ipynb", ".md", ".html", ".htm", ".css"}
READERS = {"open", "read_csv", "read_table", "read_excel", "read_json",
           "read_parquet", "read_pickle", "imread", "loadtxt", "genfromtxt"}
ALIASES = {"PIL": "pillow", "sklearn": "scikit-learn", "cv2": "opencv-python",
           "yaml": "pyyaml", "bs4": "beautifulsoup4", "Bio": "biopython"}


def entries(source):
    if isinstance(source, dict):
        for name, item in source.items():
            yield name, item["size"], False, lambda: item.get("text", "").encode()
        return
    if isinstance(source, Path) and source.is_dir():
        for root, dirs, files in os.walk(source, onerror=raise_error):
            for name in sorted(dirs + files):
                path = Path(root) / name
                link = path.is_symlink() or getattr(path, "is_junction", lambda: False)()
                if name in dirs:
                    if name in IGNORE or link:
                        dirs.remove(name)
                    if not link:
                        continue
                size = 0 if link else path.stat().st_size
                if link or path.is_file():
                    yield path.relative_to(source).as_posix(), size, link, path.read_bytes
    else:
        with zipfile.ZipFile(source) as z:
            for info in z.infolist():
                if not info.is_dir():
                    yield (info.filename, info.file_size,
                           stat.S_ISLNK(info.external_attr >> 16), lambda: z.read(info))


def raise_error(error):
    raise error


def norm(name):
    return unicodedata.normalize("NFC", name).casefold()


def package(name):
    return re.sub(r"[-_.]+", "-", name).lower()


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in {"src", "href", "poster"} and value:
                self.refs.append((self.getpos()[0], value))


class Scan:
    def __init__(self):
        self.files = set()
        self.folded = {}
        self.text = {}
        self.issues = []
        self.declared = set()
        self.imports = {}
        self.omitted = 0

    def flag(self, level, code, path, detail, fix, line=0):
        if len(self.issues) >= 1500:
            self.omitted += 1
            return
        self.issues.append(dict(level=level, code=code, path=path, line=line,
                                detail=detail, fix=fix))

    def inspect(self, source):
        total = 0
        for count, (raw, size, link, read) in enumerate(entries(source), 1):
            if count > MAX_FILES:
                raise ValueError("More than 10,000 entries. Scan a smaller project.")
            name = raw.replace("\\", "/")
            if name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in name.split("/"):
                self.flag("error", "unsafe-path", raw, "Outside the project root",
                          "Rebuild the archive using relative paths.")
                continue
            name = pp.normpath(name)
            parts = name.split("/")
            if any(p in IGNORE for p in parts):
                continue
            if link:
                self.flag("warning", "link", name, "Link target was not followed",
                          "Bundle the actual file if the recipient needs it.")
                continue
            if name in self.files:
                self.flag("error", "duplicate", name, "Duplicate file entry",
                          "Keep one unambiguous copy.")
                continue
            self.files.add(name)
            for i, part in enumerate(parts, 1):
                prefix = "/".join(parts[:i])
                other = self.folded.setdefault(norm(prefix), prefix)
                if other != prefix:
                    self.flag("error", "collision", name, f"{prefix} overlaps {other}",
                              "Rename paths to distinguish them on case-insensitive systems.")
                    break
                if (re.search(r'[<>:"|?*\x00-\x1f]|[ .]$', part) or
                        re.match(r"(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)", part)):
                    self.flag("error", "windows-name", name, f"Invalid Windows name: {part}",
                              "Rename this component and update references.")
                    break
            if len(name) > 220:
                self.flag("warning", "long-path", name, "Little room for a destination prefix",
                          "Shorten nested folders.")
            if size > 100 * 1024 ** 2:
                self.flag("warning", "large-file", name, f"{size/1024**2:.1f} MiB",
                          "Consider external data hosting or Git LFS.")
            if parts[-1] in {".env", "id_rsa", "id_ed25519"}:
                self.flag("warning", "private-file", name, "Potentially private filename",
                          "Review before sharing and replace with a sanitized example.")
            if pp.splitext(name)[1].lower() not in TEXT and parts[-1] not in {
                    "requirements.txt", "pyproject.toml"}:
                continue
            if size > MAX_TEXT or total + size > MAX_TOTAL:
                self.flag("warning", "skipped", name, "Text inspection limit reached",
                          "Inspect this file separately.")
                continue
            try:
                data = read()
                total += len(data)
                self.text[name] = data.decode("utf-8-sig")
            except (UnicodeError, OSError, RuntimeError, zipfile.BadZipFile):
                self.flag("warning", "unreadable", name, "Cannot read UTF-8 content",
                          "Check encoding, archive integrity and encryption.")
        if not self.files:
            self.flag("warning", "empty", ".", "No regular files detected", "Check the input.")
        heads = {p.split("/")[0] for p in self.files}
        self.root = next(iter(heads)) if len(heads) == 1 and all("/" in p for p in self.files) else ""
        self.by_name = {}
        for p in sorted(self.files):
            self.by_name.setdefault(norm(pp.basename(p)), []).append(p)
        for name, text in sorted(self.text.items()):
            try:
                self.parse(name, text)
            except (ValueError, KeyError, SyntaxError, TypeError, AttributeError, RecursionError):
                self.flag("warning", "parse", name, "Could not parse all content",
                          "Check syntax or inspect manually.")
        local = {pp.splitext(pp.basename(p))[0] for p in self.files if p.endswith(".py")}
        local.update(s for p in self.files for s in p.split("/")[:-1])
        for module, (name, line) in sorted(self.imports.items()):
            dist = ALIASES.get(module, module)
            if module not in sys.stdlib_module_names | local and package(dist) not in self.declared:
                self.flag("warning", "dependency", name, f"Import {module} has no matching declaration",
                          f"Check whether {dist} belongs in requirements.txt or pyproject.toml.", line)
        self.issues.sort(key=lambda x: (x["level"], x["path"], x["line"]))
        return dict(files=len(self.files), inspected=len(self.text), issues=self.issues,
                    omitted=self.omitted)

    def reference(self, name, line, ref, web=False):
        if not ref or not isinstance(ref, str):
            return
        if web:
            if re.match(r"(?i)^(?:[a-z][\w+.-]*:|//)", ref) and not re.match(r"(?i)^([a-z]:[\\/]|file:)", ref):
                return
            ref = unquote(re.split(r"[?#]", ref)[0])
            if not ref:
                return
        ref = ref.replace("\\", "/")
        base = pp.dirname(name)
        target = pp.normpath(pp.join(base, ref))
        choices = self.by_name.get(norm(pp.basename(ref)), [])
        fix = ("Try " + pp.relpath(choices[0], base or ".") + " relative to this file."
               if len(choices) == 1 else "Include the file or update its relative path.")
        if re.match(r"(?i)^(?:/|[a-z]:/|~/|file:)", ref):
            self.flag("warning", "absolute", name, ref, fix, line)
        elif target == ".." or target.startswith("../"):
            self.flag("error", "outside", name, ref, fix, line)
        elif target in self.files or self.folded.get(norm(target)) == target or target == ".":
            return
        elif norm(target) in self.folded:
            self.flag("error", "case", name, ref, "Use exact spelling: " + self.folded[norm(target)], line)
        elif not web and pp.normpath(pp.join(self.root, ref)) in self.files:
            self.flag("warning", "cwd", name, ref, "Requires running from the project root. " + fix, line)
        else:
            self.flag("error", "missing", name, ref, fix, line)

    def parse(self, name, text):
        ext = pp.splitext(name)[1].lower()
        if pp.basename(name) == "requirements.txt":
            deps = text.splitlines()
        elif pp.basename(name) == "pyproject.toml":
            deps = tomllib.loads(text).get("project", {}).get("dependencies", [])
        elif ext == ".py":
            return self.python(name, text)
        elif ext == ".ipynb":
            for cell in json.loads(text)["cells"]:
                src = "".join(cell.get("source", []))
                if cell.get("cell_type") == "code":
                    try:
                        self.python(name, "\n".join(l if not l.lstrip().startswith(("%", "!"))
                                                    else "" for l in src.splitlines()))
                    except SyntaxError:
                        self.flag("warning", "parse", name, "Skipped a non-Python cell", "Check manually.")
                elif cell.get("cell_type") == "markdown":
                    self.markup(name, src, ".md")
            return
        else:
            return self.markup(name, text, ext)
        for dep in deps:
            match = re.match(r"\s*([\w.-]+)", dep)
            if match:
                self.declared.add(package(match.group(1)))

    def markup(self, name, text, ext):
        if ext in {".htm", ".html"}:
            parser = Links()
            parser.feed(text)
            for line, ref in parser.refs:
                self.reference(name, line, ref, True)
            return
        pattern = r"\]\(\s*<?([^)\s>]+)" if ext == ".md" else r"""url\(\s*['"]?([^'")]+)"""
        for line, data in enumerate(text.splitlines(), 1):
            for ref in re.findall(pattern, data):
                self.reference(name, line, ref, True)

    def python(self, name, text):
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import):
                for item in node.names:
                    self.imports.setdefault(item.name.split(".")[0], (name, node.lineno))
            if isinstance(node, ast.ImportFrom) and not node.level and node.module:
                self.imports.setdefault(node.module.split(".")[0], (name, node.lineno))
            if not isinstance(node, ast.Call):
                continue
            func = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if isinstance(node.func, ast.Attribute) and func in {"open", "read_text", "read_bytes"}:
                obj = node.func.value
                if isinstance(obj, ast.Call) and getattr(obj.func, "id", "") == "Path":
                    if len(obj.args) == 1 and isinstance(obj.args[0], ast.Constant):
                        mode = node.args[0] if node.args else next(
                            (k.value for k in node.keywords if k.arg == "mode"), None)
                        if func != "open" or not (isinstance(mode, ast.Constant)
                                                  and re.search("[wax]", str(mode.value))):
                            self.reference(name, node.lineno, obj.args[0].value)
                    continue
                if not isinstance(obj, ast.Name) or obj.id not in {"io", "Image", "gzip", "bz2", "lzma"}:
                    continue
            if func not in READERS:
                continue
            kw = {k.arg: k.value for k in node.keywords}
            arg = node.args[0] if node.args else kw.get("file", kw.get("filepath_or_buffer"))
            mode = node.args[1] if len(node.args) > 1 else kw.get("mode")
            if func == "open" and isinstance(mode, ast.Constant) and re.search("[wax]", str(mode.value)):
                continue
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                if not arg.value.startswith(("http://", "https://", "s3://")):
                    self.reference(name, node.lineno, arg.value)


def scan(source):
    if isinstance(source, bytes):
        source = io.BytesIO(source)
    elif isinstance(source, (str, os.PathLike)):
        source = Path(source)
    return Scan().inspect(source)

