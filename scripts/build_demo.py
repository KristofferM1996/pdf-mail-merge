"""Puts the web page together in _site: the page, the real rules and Python for the browser.

python scripts/build_demo.py          build
python scripts/build_demo.py --serve  build, and open it on http://localhost:8125
"""

import base64
import functools
import hashlib
import http.server
import io
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from importlib.metadata import files
from pathlib import Path

import pypdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_site"
PYODIDE = "https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz"
# The same checksum that npm uses. Another file than the one I tested stops the build.
SHA512 = "74Wq1kXOC+CCEzAfxuRAO701nAcCMLjf8NrwvWpu8S41dVMXwXmLQ05dYB+F4e46AdnGo0oq7YHSVUpHsoarLQ=="
NEEDED = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip")
NEEDED += ("pyodide-lock.json",)
PROGRAM = ("notices/*.py", "notices/body.txt", "demo_site/*.py", "data/make_notices.py")
PROGRAM += ("data/recipients-1000.csv", "data/notices-1000/*.pdf")


def get_python() -> None:
    folder = OUT / "pyodide"
    # The checksum is saved last, so a stopped download or another version is never used.
    done = folder / "checksum.txt"
    if done.exists() and done.read_text(encoding="ascii") == SHA512:
        return
    with urllib.request.urlopen(PYODIDE, timeout=60) as answer:
        data = answer.read()
    if base64.b64encode(hashlib.sha512(data).digest()).decode() != SHA512:
        raise SystemExit("Pyodide does not have the expected checksum")
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as package:
        for name in NEEDED:
            (folder / name).write_bytes(package.extractfile(f"package/{name}").read())
    done.write_text(SHA512, encoding="ascii")


def build() -> None:
    get_python()
    # Files that were deleted from the project must not stay on the page.
    for old in OUT.iterdir():
        if old.name != "pyodide":
            shutil.rmtree(old) if old.is_dir() else old.unlink()
    shutil.copytree(ROOT / "site", OUT, dirs_exist_ok=True)
    with zipfile.ZipFile(OUT / "program.zip", "w", zipfile.ZIP_DEFLATED) as package:
        for pattern in PROGRAM:
            for file in sorted(ROOT.glob(pattern)):
                package.write(file, file.relative_to(ROOT))
        # The same version of pypdf that the tests use. It is plain Python, so it also runs in a browser.
        library = Path(pypdf.__file__).parent
        for file in sorted(library.rglob("*.py")):
            package.write(file, Path("pypdf") / file.relative_to(library))
        licence = next(f for f in files("pypdf") if f.name.startswith("LICENSE"))
        package.write(licence.locate(), "pypdf/LICENSE")


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = http.server.SimpleHTTPRequestHandler.extensions_map | {
        ".mjs": "text/javascript",
        ".js": "text/javascript",
        ".wasm": "application/wasm",
    }

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    build()
    print("Built _site")
    if "--serve" in sys.argv:
        print("http://localhost:8125")
        address = ("127.0.0.1", 8125)
        handler = functools.partial(Handler, directory=OUT)
        http.server.ThreadingHTTPServer(address, handler).serve_forever()
