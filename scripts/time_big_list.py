"""Times the program on 1000 people, reads every draft back, and saves the times for the web page."""

import csv
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date
from email import policy
from email.parser import BytesParser
from pathlib import Path

from pypdf import PdfWriter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from notices.check import compare, read_notice  # noqa: E402

LIST = ROOT / "data" / "recipients-1000.csv"
NOTICES = ROOT / "data" / "notices-1000"


def make_larger(folder, size):
    """Copies the notices, and hides random data in them so each is at least `size` bytes."""
    folder.mkdir()
    for path in NOTICES.glob("*.pdf"):
        writer = PdfWriter(clone_from=path)
        writer.add_attachment("filler.bin", os.urandom(size))
        writer.write(folder / path.name)


def run(notices, output):
    shutil.rmtree(output, ignore_errors=True)
    command = [sys.executable, "-m", "notices", LIST, notices, "--output", output]
    start = time.perf_counter()
    subprocess.run(command, cwd=ROOT, check=True, capture_output=True)  # noqa: S603
    return time.perf_counter() - start


def check(output):
    """Opens every draft, and looks for the person's company inside the PDF that is attached."""
    with LIST.open(encoding="utf-8", newline="") as file:
        companies = {row["email"]: row for row in csv.DictReader(file)}
    contents = {}
    drafts = list(output.glob("*/*.eml"))
    for path in drafts:
        draft = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
        [attachment] = draft.iter_attachments()
        data = attachment.get_content()
        if data not in contents:
            contents[data] = read_notice(data)
        person = companies.pop(draft["To"])
        assert not compare(contents[data], person["company_no"], person["company"]), path
    assert len(drafts) == 1000 and not companies


def main():
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        make_larger(folder / "larger", 200_000)
        seconds = {}
        for name, notices in (("small", NOTICES), ("larger", folder / "larger")):
            # The middle one of five runs. The time includes starting Python.
            seconds[name] = round(statistics.median(run(notices, folder / "output") for _ in range(5)), 1)
            check(folder / "output")
        larger_kb = round(statistics.mean(p.stat().st_size for p in (folder / "larger").iterdir()) / 1000)
    computer = f"{platform.system()} {platform.release()}"
    data = {"date": f"{date.today()}", "computer": computer, "seconds": seconds, "larger_kb": larger_kb}
    (ROOT / "site" / "measured.json").write_text(json.dumps(data) + "\n", encoding="utf-8", newline="\n")
    print(data)


if __name__ == "__main__":
    main()
