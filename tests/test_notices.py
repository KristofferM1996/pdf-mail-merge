import csv
import sys
from email import policy
from email.parser import BytesParser
from pathlib import Path

import pytest

from notices.__main__ import main
from notices.check import Recipient, check_all, find_notice, read_list

DATA = Path(__file__).resolve().parent.parent / "data"
sys.path.insert(0, str(DATA))
from make_notices import make_notice  # noqa: E402

NORA = Recipient(2, "Nora Eksempel", "nora@example.com", "2001", "Fjordbris AS")
EMIL = Recipient(3, "Emil Testmann", "emil@example.com", "2001", "Fjordbris AS")


@pytest.fixture
def folder(tmp_path):
    make_notice(tmp_path / "2001 notice.pdf", "2001", "Fjordbris AS")
    return tmp_path


GOOD = ("recipients.csv", "notices")
MISTAKES = ("recipients-with-mistakes.csv", "notices-with-mistakes")


def run_example(output, example):
    files = [str(DATA / name) for name in example]
    main([*files, "--body", str(DATA / "body.txt"), "--output", str(output)])
    return next(output.iterdir())


def read_drafts(folder):
    return [BytesParser(policy=policy.default).parsebytes(p.read_bytes()) for p in sorted(folder.glob("*.eml"))]


def test_everyone_in_a_company_gets_the_same_notice(folder):
    assert [path.name for _, path, _ in check_all([NORA, EMIL], folder)] == ["2001 notice.pdf"] * 2


def test_part_of_a_number_is_not_a_match(folder):
    assert find_notice("200", "Fjordbris AS", folder) == (None, "there is no notice for the company")


def test_two_notices_for_one_company_are_never_guessed_between(folder):
    make_notice(folder / "2001 notice (1).pdf", "2001", "Fjordbris AS")
    assert find_notice("2001", "Fjordbris AS", folder) == (None, "there are 2 notices for the company")


@pytest.mark.parametrize("number, company", [("2002", "Fjordbris AS"), ("2001", "Nordlys Verksted AS")])
def test_a_file_with_the_right_name_and_wrong_contents_is_refused(tmp_path, number, company):
    make_notice(tmp_path / "2001.pdf", number, company)
    assert find_notice("2001", "Fjordbris AS", tmp_path) == (None, "the notice does not name the company")


@pytest.mark.parametrize("content", [b"", b"not a pdf"])
def test_a_damaged_file_is_refused(tmp_path, content):
    (tmp_path / "2001.pdf").write_bytes(content)
    assert find_notice("2001", "Fjordbris AS", tmp_path) == (None, "the notice cannot be read")


@pytest.mark.parametrize("email", ["nora", "nora@example", "nora@example.com, emil@example.com", "a@b.no\nBcc: c@d.no"])
def test_bad_addresses_are_refused(folder, email):
    row = Recipient(2, "Nora Eksempel", email, "2001", "Fjordbris AS")
    assert check_all([row], folder)[0][1:] == (None, "the email address is not valid")


def test_an_address_listed_twice_is_not_used(folder):
    again = Recipient(3, "Nora Eksempel", "NORA@example.com", "2001", "Fjordbris AS")
    assert [path for _, path, _ in check_all([NORA, again], folder)] == [None, None]


def test_a_list_without_a_required_column_is_refused(tmp_path):
    path = tmp_path / "list.csv"
    path.write_text("name,email\nNora,nora@example.com\n", encoding="utf-8")
    with pytest.raises(ValueError, match="company_no, company"):
        read_list(path)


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
        "7": "the email address is not valid", "8": "the notice does not name the company",
        "9": "there are 2 notices for the company", "10": "there is no notice for the company",
        "11": "the email address is in the list more than once",
        "12": "the email address is in the list more than once", "13": "missing email",
    }
    assert "@" not in text and "Nora" not in text


def test_notices_nobody_gets_are_listed(tmp_path, capsys):
    run_example(tmp_path, MISTAKES)
    assert "Not used: 2006 notice.pdf" in capsys.readouterr().out
