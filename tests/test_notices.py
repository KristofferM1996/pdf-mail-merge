import csv
import json
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from notices.__main__ import main
from notices.check import Notices, Recipient, check_all, clean_email, read_list
from notices.drafts import write_draft

DATA = Path(__file__).resolve().parent.parent / "data"
sys.path.insert(0, str(DATA))
from make_notices import make_notice, make_pdf  # noqa: E402

NORA = Recipient(2, "Nora Eksempel", "nora@example.com", "2001", "Fjordbris AS")
EMIL = Recipient(3, "Emil Testmann", "emil@example.com", "2001", "Fjordbris AS")
HEADER = "name,email,company_no,company\n"
NORA_ROW = "Nora Eksempel,nora@example.com,2001,Fjordbris AS\n"


@pytest.fixture
def folder(tmp_path):
    make_notice(tmp_path / "2001 notice.pdf", "2001", "Fjordbris AS")
    return tmp_path


GOOD = ("recipients.csv", "notices")
MISTAKES = ("recipients-with-mistakes.csv", "notices-with-mistakes")


def run_example(output, example):
    main([*(str(DATA / name) for name in example), "--output", str(output)])
    return next(output.iterdir())


def read_drafts(folder):
    return [BytesParser(policy=policy.default).parsebytes(p.read_bytes()) for p in sorted(folder.glob("*.eml"))]


def find(company_no, company, folder):
    notice, reason = Notices(folder).find(company_no, company)
    return notice.name if notice else None, reason


def write_list(folder, text, encoding="utf-8"):
    path = folder / "list.csv"
    path.write_bytes(text.encode(encoding))
    return path


def run_list(folder, text, *options):
    """Runs the whole program on a list, and returns (what it returned, the output folder)."""
    result = main([str(write_list(folder, text)), str(folder), "--output", str(folder / "output"), *options])
    return result, next((folder / "output").iterdir(), None) if (folder / "output").exists() else None


def read_report(output):
    return list(csv.DictReader((output / "report.csv").read_text(encoding="utf-8-sig").splitlines()))


# Finding the right notice


def test_everyone_in_a_company_gets_the_same_notice(folder):
    checked = check_all([NORA, EMIL], Notices(folder))
    assert [notice.name for _, notice, _ in checked] == ["2001 notice.pdf"] * 2


def test_part_of_a_number_is_not_a_match(folder):
    assert find("200", "Fjordbris AS", folder) == (None, "there is no notice for the company")


def test_two_notices_for_one_company_are_never_guessed_between(folder):
    make_notice(folder / "2001 notice (1).PDF", "2001", "Fjordbris AS")
    assert find("2001", "Fjordbris AS", folder) == (None, "there are 2 notices for the company")


def test_the_file_ending_can_have_capital_letters(tmp_path):
    make_notice(tmp_path / "2001 notice.PDF", "2001", "Fjordbris AS")
    assert find("2001", "Fjordbris AS", tmp_path) == ("2001 notice.PDF", "")


@pytest.mark.parametrize("date", ["2026-12-01", "01.12.2026"])
def test_a_date_in_the_file_name_is_not_a_company_number(tmp_path, date):
    make_notice(tmp_path / f"{date} 2001 notice.pdf", "2001", "Fjordbris AS")
    assert find("2001", "Fjordbris AS", tmp_path)[0]
    for part in ("12", "2026"):
        assert find(part, "Fjordbris AS", tmp_path) == (None, "there is no notice for the company")


@pytest.mark.parametrize(
    "number, company, reason",
    [
        ("2002", "Fjordbris AS", "the notice has another company number"),
        ("2001", "Nordlys Verksted AS", "the notice has another company name"),
        ("2001", "Storfjordbris AS", "the notice has another company name"),
        ("2001", "Fjordbris ASA", "the notice has another company name"),
    ],
)
def test_a_file_with_the_right_name_and_wrong_contents_is_refused(tmp_path, number, company, reason):
    make_notice(tmp_path / "2001.pdf", number, company)
    assert find("2001", "Fjordbris AS", tmp_path) == (None, reason)


@pytest.mark.parametrize(
    "extra",
    [["Sister company: Fjordbris AS (2001)"], ["Founded: 2001", "We work with Fjordbris AS"], ["Fjordbris AS", "2001"]],
)
def test_another_companys_notice_that_mentions_this_one_is_refused(tmp_path, extra):
    make_pdf(tmp_path / "2001.pdf", ["Company: Vestfjordbris AS", "Company number: 2002", *extra])
    assert find("2001", "Fjordbris AS", tmp_path) == (None, "the notice has another company number")


def test_a_notice_without_the_two_lines_is_refused(tmp_path):
    make_pdf(tmp_path / "2001.pdf", ["Notice to Fjordbris AS", "2001"])
    assert find("2001", "Fjordbris AS", tmp_path)[1] == "the notice does not have the lines Company and Company number"


def test_a_second_page_for_another_company_is_found(tmp_path):
    writer = PdfWriter()
    for number, company in (("2001", "Fjordbris AS"), ("2002", "Nordlys Verksted AS")):
        make_notice(tmp_path / "page.pdf", number, company)
        writer.append(tmp_path / "page.pdf")
    writer.write(tmp_path / "2001.pdf")
    assert len(PdfReader(tmp_path / "2001.pdf").pages) == 2
    assert find("2001", "Fjordbris AS", tmp_path) == (None, "the notice is for more than one company")


def test_numbers_in_groups_and_two_ways_to_write_a_letter_are_the_same(tmp_path):
    make_notice(tmp_path / "987 654 321 notice.pdf", "987 654 321", "Bølgen  Kafé (Nord) AS")
    row = Recipient(2, "Nora", "nora@example.com", "987654321", "bølgen Kafe\u0301 (Nord) AS")
    assert check_all([row], Notices(tmp_path))[0][1].name == "987 654 321 notice.pdf"


@pytest.mark.parametrize("content", [b"", b"not a pdf"])
def test_a_damaged_file_is_refused(tmp_path, content):
    (tmp_path / "2001.pdf").write_bytes(content)
    assert find("2001", "Fjordbris AS", tmp_path) == (None, "the notice cannot be read")


def test_an_unexpected_error_in_one_pdf_does_not_stop_the_others(folder, monkeypatch):
    make_notice(folder / "2002 notice.pdf", "2002", "Nordlys Verksted AS")
    damaged = (folder / "2001 notice.pdf").read_bytes()

    def read(file):
        if file.getvalue() == damaged:
            raise KeyError("/Kids")
        return PdfReader(file)

    monkeypatch.setattr("notices.check.PdfReader", read)
    jonas = Recipient(3, "Jonas", "jonas@example.com", "2002", "Nordlys Verksted AS")
    checked = check_all([NORA, jonas], Notices(folder))
    assert [reason for _, _, reason in checked] == ["the notice cannot be read", ""]


@pytest.mark.parametrize("algorithm", ["RC4-128", "AES-256"])
@pytest.mark.parametrize("password, reason", [("", ""), ("secret", "the notice is locked with a password")])
def test_a_protected_pdf_is_used_only_if_it_opens_without_a_password(folder, algorithm, password, reason):
    path = folder / "2001 notice.pdf"
    writer = PdfWriter(clone_from=path)
    writer.encrypt(password, "owner", algorithm=algorithm)
    writer.write(path)
    assert find("2001", "Fjordbris AS", folder)[1] == reason


def test_a_pdf_without_text_is_refused(tmp_path):
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.write(tmp_path / "2001.pdf")
    assert find("2001", "Fjordbris AS", tmp_path) == (None, "the notice has no text, so it may be scanned")


def test_the_pdf_that_was_checked_is_the_one_that_is_attached(folder):
    path = folder / "2001 notice.pdf"
    right = path.read_bytes()
    [(recipient, notice, _)] = check_all([NORA], Notices(folder))
    make_notice(path, "2002", "Nordlys Verksted AS")
    write_draft(recipient, notice, "Notice", "Hello", folder)
    [attachment] = read_drafts(folder)[0].iter_attachments()
    assert attachment.get_content() == right


# The list


@pytest.mark.parametrize(
    "email",
    ["nora", "nora@example", "nora@example.com, emil@example.com", "a@b.no\nBcc: c@d.no", "nora@example..com",
     "nora@example.com.", "nora@.example.com", ".nora@example.com", "no..ra@example.com", "nora@[example.com",
     "nora(x)@example.com", "nora@example.com)", "a:b@example.com", 'nora"x@example.com', "nora\x00@example.com",
     "kåre@example.com", "nora@-example.com", "nora@example.c", "nora@straße.com", "a@b@example.com"],
)  # fmt: skip
def test_bad_addresses_are_refused(folder, email):
    row = Recipient(2, "Nora Eksempel", email, "2001", "Fjordbris AS")
    assert check_all([row], Notices(folder))[0][1:] == (None, "the email address is not valid")


@pytest.mark.parametrize(
    "email, written",
    [("nora.o'neil+x@mail.example.com", "nora.o'neil+x@mail.example.com"), ("nora@Bølgen.no", "nora@xn--blgen-vua.no")],
)
def test_good_addresses_are_written_so_that_email_programs_understand_them(folder, email, written):
    [(recipient, notice, _)] = check_all([Recipient(2, "Nora", email, "2001", "Fjordbris AS")], Notices(folder))
    write_draft(recipient, notice, "Notice", "Hello", folder)
    [address] = read_drafts(folder)[0]["To"].addresses
    assert address.addr_spec == written == clean_email(email)


@pytest.mark.parametrize(
    "first, second",
    [("nora@example.com", "NORA@example.com"), ("nora@bølgen.no", "nora@xn--blgen-vua.no")],
)
def test_an_address_listed_twice_is_not_used(folder, first, second):
    rows = [Recipient(line, "Nora", email, "2001", "Fjordbris AS") for line, email in ((2, first), (3, second))]
    assert [notice for _, notice, _ in check_all(rows, Notices(folder))] == [None, None]


@pytest.mark.parametrize("number", ["n", "A2001", "2001.0"])
def test_a_company_number_must_be_a_number(folder, number):
    row = Recipient(2, "Nora", "nora@example.com", number, "Fjordbris AS")
    assert check_all([row], Notices(folder))[0][1:] == (None, "the company number is not a number")


@pytest.mark.parametrize("company", ["AS", "Fjord", "bris AS"])
def test_part_of_a_company_name_is_not_enough(folder, company):
    assert find("2001", company, folder) == (None, "the notice has another company name")


def test_a_comma_inside_a_company_name_is_noticed(folder):
    rows = read_list(write_list(folder, HEADER + "Nora,nora@example.com,2001,Fjord,bris AS\n"))
    assert check_all(rows, Notices(folder))[0][1:] == (None, "the row has more cells than the header")


@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
def test_lists_from_excel_can_be_read(tmp_path, delimiter):
    text = " Name ,EMAIL,Company_no,Company\r\nNora Eksempel,nora@example.com,2001,Fjordbris AS\r\n,,,\r\n"
    assert read_list(write_list(tmp_path, text.replace(",", delimiter), "utf-8-sig")) == [NORA]


@pytest.mark.parametrize(
    "text, encoding, message",
    [
        ("name,email\nNora,nora@example.com\n", "utf-8", "needs these columns: name, email, company_no, company"),
        ("", "utf-8", "needs these columns"),
        (HEADER, "utf-8", "no people"),
        (HEADER + "Ingrid Prøve,ingrid@example.com,2001,Fjordbris AS\n", "cp1252", "CSV UTF-8"),
        (HEADER + NORA_ROW, "utf-16", "CSV UTF-8"),
        ("name,email,Email,company_no,company\nNora,a@b.no,c@d.no,2001,X\n", "utf-8", "more than one.*: email"),
        (HEADER + NORA_ROW + '"Emil,emil@example.com,2001,X\nSara,s@example.com,2001,X\n', "utf-8", "cannot be read"),
        (HEADER + '"Emil,e@example.com,2001,X\nSara",s@example.com,2001,X\n', "utf-8", "line break"),
    ],
)
def test_a_list_that_can_be_misunderstood_is_refused(tmp_path, text, encoding, message):
    with pytest.raises(ValueError, match=message):
        read_list(write_list(tmp_path, text, encoding))


# The drafts and the report


def test_example_drafts_have_the_right_person_and_the_right_file(tmp_path):
    drafts = read_drafts(run_example(tmp_path, MISTAKES))
    files = {}
    for draft in drafts:
        [attachment] = draft.iter_attachments()
        files[draft["To"]] = attachment.get_filename()
        assert attachment.get_content() == (DATA / MISTAKES[1] / attachment.get_filename()).read_bytes()
        assert draft["X-Unsent"] == "1"
    assert files == {
        "nora@example.com": "2001 notice.pdf", "emil@example.com": "2001 notice.pdf",
        "ingrid@example.com": "2001 notice.pdf", "jonas@example.com": "2002 notice.pdf",
        "sara@example.com": "2002 notice.pdf",
    }
    assert "Hello Ingrid Prøve," in drafts[2].get_body().get_content()


def test_the_ordinary_example_leaves_one_row_for_a_person(tmp_path):
    output = run_example(tmp_path, GOOD)
    rows = list(csv.DictReader((output / "report.csv").read_text(encoding="utf-8-sig").splitlines()))
    assert [row["line"] for row in rows if row["status"] != "draft"] == ["13"]
    assert len(read_drafts(output)) == 11


def test_example_report_explains_every_row_without_names(tmp_path):
    text = (run_example(tmp_path, MISTAKES) / "report.csv").read_text(encoding="utf-8-sig")
    rows = list(csv.DictReader(text.splitlines()))
    assert {row["line"]: row["reason"] for row in rows if row["status"] == "needs review"} == {
        "7": "the email address is not valid", "8": "the notice has another company number",
        "9": "there are 2 notices for the company", "10": "there is no notice for the company",
        "11": "the email address is in the list more than once",
        "12": "the email address is in the list more than once", "13": "missing email",
    }
    assert "@" not in text and "Nora" not in text


def test_notices_that_were_not_used_are_explained(tmp_path, capsys):
    output = run_example(tmp_path, MISTAKES)
    text = capsys.readouterr().out
    assert "Nobody gets: 2006 notice.pdf" in text and "Not attached: 2003 notice.pdf" in text
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert summary["notices_nobody_gets"] == ["2006 notice.pdf"]
    assert summary["notices_stopped"] == ["2003 notice.pdf", "2004 notice (1).pdf", "2004 notice.pdf"]
    assert (summary["status"], summary["people"], summary["drafts"], summary["needs_review"], summary["failed"]) == (
        "finished, needs review", 12, 5, 7, 0,
    )  # fmt: skip
    assert summary["started"] <= summary["finished"]


def test_the_result_says_if_a_person_has_to_look(folder):
    assert run_list(folder, HEADER + NORA_ROW)[0] == 0
    assert run_list(folder, HEADER + NORA_ROW + "Emil,emil,2001,Fjordbris AS\n")[0] == 3


def test_a_draft_that_cannot_be_saved_does_not_stop_the_rest(folder, monkeypatch):
    write = Path.write_bytes

    def write_or_fail(path, data):
        if path.name == "line-0002.eml":
            write(path, data[:10])
            raise OSError("The disk is full")
        return write(path, data)

    text = HEADER + NORA_ROW + "Emil,emil@example.com,2001,Fjordbris AS\n"
    write_list(folder, text)
    monkeypatch.setattr(Path, "write_bytes", write_or_fail)
    result, output = run_list(folder, text)
    assert result == 1
    assert [row["status"] for row in read_report(output)] == ["failed", "draft"]
    assert [path.name for path in output.glob("*.eml")] == ["line-0003.eml"]
    assert json.loads((output / "summary.json").read_text())["status"] == "some drafts could not be saved"


def test_a_run_that_is_stopped_is_not_marked_as_finished(folder, monkeypatch):
    def stop(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr("notices.__main__.write_draft", stop)
    with pytest.raises(KeyboardInterrupt):
        run_list(folder, HEADER + NORA_ROW)
    [summary] = folder.glob("output/*/summary.json")
    assert json.loads(summary.read_text())["status"] == "not finished"


def test_a_dry_run_makes_no_files(folder, capsys):
    result, output = run_list(folder, HEADER + NORA_ROW + "Emil,emil,2001,Fjordbris AS\n", "--dry-run")
    assert (result, output) == (3, None)
    assert "Line 3: the email address is not valid" in capsys.readouterr().out


@pytest.mark.parametrize(
    "options, message",
    [
        (["--subject", "a\nBcc: x@example.com"], "one line"),
        (["--subject", "To {Name}"], "Unknown field"),
        (["--from", "nobody"], "--from"),
        (["--body", "missing.txt"], "missing.txt"),
    ],
)
def test_wrong_options_are_refused_before_any_files_are_made(folder, capsys, options, message):
    with pytest.raises(SystemExit) as stopped:
        run_list(folder, HEADER + NORA_ROW, *options)
    assert stopped.value.code == 2 and message in capsys.readouterr().err
    assert not (folder / "output").exists()


def test_the_program_can_be_run_from_any_folder_with_its_own_fields(folder, monkeypatch):
    monkeypatch.chdir(folder)
    row = "{company},nora@example.com,2001,Fjordbris AS\n"
    options = ["--subject", "To {name} at {company}", "--from", "hr@example.com"]
    [draft] = read_drafts(run_list(folder, HEADER + row, *options)[1])
    assert draft["Subject"] == "To {company} at Fjordbris AS" and draft["From"] == "hr@example.com"
    assert "Hello {company}," in draft.get_body().get_content()


def test_the_report_has_no_personal_data_or_formulas_from_the_list(folder):
    (folder / "2001 notice.pdf").rename(folder / "=1+1 2001.pdf")
    text = HEADER + NORA_ROW + "Emil,2001,emil@example.com,Fjordbris AS\n"
    report = read_report(run_list(folder, text)[1])
    assert [row["company_no"] for row in report] == ["2001", ""]
    assert report[0]["notice"] == "'=1+1 2001.pdf"


def test_long_lists_keep_the_drafts_in_order(folder):
    text = HEADER + NORA_ROW + "\n" * 10_000 + "Emil,emil@example.com,2001,Fjordbris AS\n"
    output = run_list(folder, text)[1]
    assert [path.name for path in sorted(output.glob("*.eml"))] == ["line-00002.eml", "line-10003.eml"]
