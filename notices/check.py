"""Finds the notice for each company and decides who can get an email."""

import csv
import io
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader

COLUMNS = ["name", "email", "company_no", "company"]
# The notice must have these two lines. Other places in the text are not trusted.
COMPANY = re.compile(r"company\s*:\s*(.+)", re.IGNORECASE)
COMPANY_NO = re.compile(r"company number\s*:\s*(.+)", re.IGNORECASE)
LOCAL = re.compile(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*")
DOMAIN = re.compile(r"([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+(xn--[a-z0-9-]{1,58}[a-z0-9]|[a-z]{2,63})")
DATE = re.compile(r"(?<!\d)(\d{4}([-._])\d{1,2}\2\d{1,2}|\d{1,2}([-._])\d{1,2}\3\d{4})(?!\d)")


@dataclass(frozen=True)
class Recipient:
    line: int
    name: str
    email: str
    company_no: str
    company: str
    problem: str = ""


@dataclass(frozen=True)
class Notice:
    """The bytes that were checked are the bytes that get attached, also if the file changes afterwards."""

    name: str
    data: bytes


def same(text):
    """The same text written in two ways, like é as one or two characters, becomes equal."""
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def clean_number(text):
    """Company numbers are often written in groups, like 987 654 321. Returns None if it is not a number."""
    number = "".join(text.split())
    return number if re.fullmatch(r"[0-9]+", number) else None


def clean_email(email):
    """Returns the address as it must be written in an email, or None if it is not valid."""
    local, _, domain = unicodedata.normalize("NFC", email).rpartition("@")
    if not LOCAL.fullmatch(local) or len(local) > 64:
        return None
    try:
        # Domains can have letters like ø. In an email they are written with a code that starts with xn--.
        coded = domain.encode("idna").decode("ascii").lower()
        if not domain.isascii() and coded.encode("ascii").decode("idna") != domain.lower():
            return None  # the code stands for another domain, for example ss instead of ß
    except UnicodeError:
        return None
    return f"{local}@{coded}" if DOMAIN.fullmatch(coded) and len(local) + len(coded) < 254 else None


def read_list(path):
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("The list is not saved as UTF-8. In Excel, choose the file type CSV UTF-8") from None
    first = text.splitlines()[:1]
    # Excel uses semicolons in Norway, and commas in some other countries.
    for delimiter in ",;\t":
        header = [same(cell) for cell in next(csv.reader(first, delimiter=delimiter), [])]
        missing = [column for column in COLUMNS if column not in header]
        if not missing:
            break
    else:
        raise ValueError(f"The list needs these columns: {', '.join(COLUMNS)}")
    twice = [column for column in COLUMNS if header.count(column) > 1]
    if twice:
        raise ValueError(f"The list has more than one column with this name: {', '.join(twice)}")

    recipients = []
    # A stray quotation mark can join several people into one row, so the whole list is refused.
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        next(reader)
        for row in reader:
            if any("\n" in cell or "\r" in cell for cell in row):
                raise ValueError(f"There is a line break inside a cell that ends on line {reader.line_num} of the list")
            cells = [" ".join(cell.split()) for cell in row]
            if not any(cells):
                continue
            problem = "the row has more cells than the header" if any(cells[len(header) :]) else ""
            cells += [""] * (len(header) - len(cells))
            recipients.append(Recipient(reader.line_num, *(cells[header.index(c)] for c in COLUMNS), problem))
    except csv.Error as error:
        raise ValueError(f"Line {reader.line_num} of the list cannot be read: {error}") from None
    if not recipients:
        raise ValueError("There are no people in the list")
    return recipients


def read_notice(data):
    """Returns (company numbers, company names, reason). The reason says why the PDF could not be read."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            return set(), set(), "the notice is locked with a password"
        lines = [line.strip() for page in reader.pages for line in page.extract_text().splitlines()]
    except Exception:  # a damaged PDF can make pypdf raise almost anything, and must not stop the other companies
        return set(), set(), "the notice cannot be read"
    if not any(lines):
        return set(), set(), "the notice has no text, so it may be scanned"
    numbers = {clean_number(found[1]) for line in lines if (found := COMPANY_NO.fullmatch(line))}
    names = {same(found[1]) for line in lines if (found := COMPANY.fullmatch(line))}
    return numbers, names, ""


def compare(content, company_no, company):
    """Returns why the notice is not for this company, or an empty text if it is."""
    numbers, names, reason = content
    if reason:
        return reason
    if not numbers or not names:
        return "the notice does not have the lines Company and Company number"
    if len(numbers) > 1 or len(names) > 1:
        return "the notice is for more than one company"
    if numbers != {clean_number(company_no)}:
        return "the notice has another company number"
    if names != {same(company)}:
        return "the notice has another company name"
    return ""


class Notices:
    """The PDFs in a folder. Each one is read once."""

    def __init__(self, folder):
        files = sorted(path for path in Path(folder).iterdir() if path.suffix.lower() == ".pdf" and path.is_file())
        # A date in the file name is not a company number.
        self.files = {path: DATE.sub(" ", path.stem) for path in files}
        self.read = {}
        self.asked_for = set()

    def find(self, company_no, company):
        """Returns (notice, "") for the company's notice, or (None, reason) if it cannot be trusted."""
        # The number must stand alone, so company 200 never gets the notice for company 2001.
        number = re.compile(rf"(?<![0-9]){' ?'.join(clean_number(company_no))}(?![0-9])")
        found = [path for path, name in self.files.items() if number.search(name)]
        self.asked_for.update(path.name for path in found)
        if not found:
            return None, "there is no notice for the company"
        if len(found) > 1:
            return None, f"there are {len(found)} notices for the company"
        [path] = found
        if path not in self.read:
            try:
                data = path.read_bytes()
            except OSError:
                return None, "the notice cannot be read"
            self.read[path] = Notice(path.name, data), read_notice(data)
        notice, content = self.read[path]
        # A file can have the wrong name, so the company must also be named inside it.
        reason = compare(content, company_no, company)
        return (None, reason) if reason else (notice, "")


def check_all(recipients, notices):
    """Returns [(recipient, notice, reason)]. The notice is None when a person has to look at the row."""
    emails = Counter((clean_email(recipient.email) or "").casefold() for recipient in recipients)
    companies = {}
    checked = []
    for recipient in recipients:
        notice = None
        empty = [column for column in COLUMNS if not getattr(recipient, column)]
        email = clean_email(recipient.email)
        number = clean_number(recipient.company_no)
        if number and recipient.company:
            company = (number, same(recipient.company))
            if company not in companies:
                companies[company] = notices.find(*company)
        if recipient.problem:
            reason = recipient.problem
        elif empty:
            reason = f"missing {', '.join(empty)}"
        elif not email:
            reason = "the email address is not valid"
        elif emails[email.casefold()] > 1:
            reason = "the email address is in the list more than once"
        elif not number:
            reason = "the company number is not a number"
        else:
            notice, reason = companies[company]
        checked.append((recipient, notice, reason))
    return checked
