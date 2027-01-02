"""Connects the web page to the real program. It runs in the visitor's browser with Pyodide."""

import csv
import io
import json
import shutil
import sys
import tempfile
from email import policy
from email.parser import BytesParser
from pathlib import Path

from pypdf import PdfReader, PdfWriter

import notices
from notices.check import Notices, check_all, compare, read_list, read_notice
from notices.drafts import write_draft

DATA = Path(__file__).resolve().parents[1] / "data"
sys.path.insert(0, str(DATA))
from make_notices import make_notice, make_pdf  # noqa: E402

SUBJECT = "Notice to employees"


class Run:
    def __init__(self, tricks=()):
        self.folder = Path(tempfile.mkdtemp())
        self.notices = self.folder / "notices"
        self.drafts = self.folder / "drafts"
        self.drafts.mkdir()
        shutil.copytree(DATA / "notices-1000", self.notices)
        self.list = self.folder / "recipients.csv"
        shutil.copy(DATA / "recipients-1000.csv", self.list)
        for trick in tricks:
            getattr(self, f"_{trick}")()
        self.body = Path(notices.__file__).with_name("body.txt").read_text(encoding="utf-8")
        self.checked = None
        self.paths = {}

    # The mistakes a visitor can make. They change the files, never the program.
    def _swap(self):
        one, two = self.notices / "3005 notice.pdf", self.notices / "3009 notice.pdf"
        first, second = one.read_bytes(), two.read_bytes()
        one.write_bytes(second)
        two.write_bytes(first)

    def _delete(self):
        (self.notices / "3008 notice.pdf").unlink()

    def _twice(self):
        make_notice(self.notices / "3002 notice (1).pdf", "3002", "Nordlys Verksted AS")

    def _address(self):
        rows = list(csv.reader(io.StringIO(self.list.read_text(encoding="utf-8"))))
        row = next(row for row in rows if row[2] == "3001")
        row[1] = row[1].replace("@", ".")
        with self.list.open("w", encoding="utf-8", newline="") as file:
            csv.writer(file, lineterminator="\n").writerows(rows)

    def _mention(self):
        # A notice for another company, which also has the right name and number in it.
        lines = ["Notice to employees", "Company: Bølgen Kafé AS", "Company number: 3004"]
        make_pdf(self.notices / "3010 notice.pdf", [*lines, "Sister company: Elvebredden Hotell AS (3010)"])

    def _lock(self):
        path = self.notices / "3003 notice.pdf"
        writer = PdfWriter(clone_from=path)
        writer.encrypt("secret", algorithm="RC4-128")
        writer.write(path)

    def check(self):
        self.checked = check_all(read_list(self.list), Notices(self.notices))
        return json.dumps([[r.company_no, reason] for r, _, reason in self.checked])

    def make(self, start, stop):
        for place, (recipient, notice, _) in enumerate(self.checked[start:stop], start):
            if notice:
                self.paths[place] = write_draft(recipient, notice, SUBJECT, self.body, self.drafts)

    def read(self, place):
        """Everything the page shows about a draft is read from the finished file."""
        recipient, notice, reason = self.checked[place]
        if not notice:
            return json.dumps({"to": recipient.email, "company": recipient.company, "reason": reason})
        draft = self._open(place)
        [attachment] = draft.iter_attachments()
        return json.dumps(
            {
                "to": draft["To"],
                "company": recipient.company,
                "subject": draft["Subject"],
                "body": draft.get_body().get_content(),
                "file": attachment.get_filename(),
                "draft": self.paths[place].name,
                "notice": PdfReader(io.BytesIO(attachment.get_content())).pages[0].extract_text().splitlines(),
            }
        )

    def count_right(self):
        """Opens every draft, and counts those where the PDF is for the person's company."""
        contents = {}
        right = 0
        for place in self.paths:
            recipient = self.checked[place][0]
            data = self.pdf(place)
            if data not in contents:
                contents[data] = read_notice(data)
            right += not compare(contents[data], recipient.company_no, recipient.company)
        return right

    def eml(self, place):
        return self.paths[place].read_bytes()

    def pdf(self, place):
        [attachment] = self._open(place).iter_attachments()
        return attachment.get_content()

    def close(self):
        shutil.rmtree(self.folder)

    def _open(self, place):
        return BytesParser(policy=policy.default).parsebytes(self.eml(place))


def companies():
    with (DATA / "recipients-1000.csv").open(encoding="utf-8", newline="") as file:
        return json.dumps(sorted({(row["company_no"], row["company"]) for row in csv.DictReader(file)}))
