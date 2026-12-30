"""Finds the notice for each company and decides who can get an email."""

import csv
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

COLUMNS = ["name", "email", "company_no", "company"]
EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")


@dataclass(frozen=True)
class Recipient:
    line: int
    name: str
    email: str
    company_no: str
    company: str


def read_list(path):
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing = [column for column in COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"The list is missing these columns: {', '.join(missing)}")
        return [Recipient(reader.line_num, *((row[c] or "").strip() for c in COLUMNS)) for row in reader]


def read_text(path):
    text = " ".join(page.extract_text() for page in PdfReader(path).pages)
    return " ".join(text.split()).casefold()


def find_notice(company_no, company, folder):
    """Returns (path, "") for the company's notice, or (None, reason) if it cannot be trusted."""
    # The number must stand alone, so company 200 never gets the notice for company 2001.
    number = re.compile(rf"(?<!\d){re.escape(company_no)}(?!\d)")
    files = [path for path in sorted(Path(folder).glob("*.pdf")) if number.search(path.stem)]
    if not files:
        return None, "there is no notice for the company"
    if len(files) > 1:
        return None, f"there are {len(files)} notices for the company"
    try:
        text = read_text(files[0])
    except (PyPdfError, OSError, ValueError):
        return None, "the notice cannot be read"
    # A file can have the wrong name, so the company must also be named inside it.
    if not number.search(text) or " ".join(company.split()).casefold() not in text:
        return None, "the notice does not name the company"
    return files[0], ""


def check_all(recipients, folder):
    """Returns [(recipient, path, reason)]. The path is None when a person has to look at the row."""
    emails = Counter(recipient.email.casefold() for recipient in recipients)
    notices = {}
    checked = []
    for recipient in recipients:
        empty = [column for column in COLUMNS if not getattr(recipient, column)]
        if empty:
            path, reason = None, f"missing {', '.join(empty)}"
        elif not EMAIL.fullmatch(recipient.email):
            path, reason = None, "the email address is not valid"
        elif emails[recipient.email.casefold()] > 1:
            path, reason = None, "the email address is in the list more than once"
        else:
            company = (recipient.company_no, recipient.company)
            if company not in notices:
                notices[company] = find_notice(*company, folder)
            path, reason = notices[company]
        checked.append((recipient, path, reason))
    return checked
