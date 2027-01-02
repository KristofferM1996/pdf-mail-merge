import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from .check import Notices, check_all, clean_email, clean_number, read_list
from .drafts import check_template, write_draft

# What the program returns. argparse returns 2 when it is started in the wrong way or the list cannot be used.
ALL_DRAFTED, FAILED, NEEDS_REVIEW = 0, 1, 3
ENDINGS = {ALL_DRAFTED: "finished", FAILED: "some drafts could not be saved", NEEDS_REVIEW: "finished, needs review"}


def read_arguments(arguments):
    parser = argparse.ArgumentParser(prog="notices", description="Make email drafts with the right notice attached")
    parser.add_argument("list", type=Path, help="CSV file with name, email, company_no and company")
    parser.add_argument("notices", type=Path, help="folder with one PDF per company")
    parser.add_argument(
        "--body", type=Path, default=Path(__file__).with_name("body.txt"), help="text with {name} and {company}"
    )
    parser.add_argument("--subject", default="Notice to employees", help="can also have {name} and {company}")
    parser.add_argument("--from", dest="sender", help="the address the drafts are from")
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--dry-run", action="store_true", help="only check the list and the PDFs, and make no files")
    args = parser.parse_args(arguments)
    try:
        if len(args.subject.splitlines()) > 1:
            raise ValueError("The subject must be on one line")
        if args.sender and not clean_email(args.sender):
            raise ValueError("The address in --from is not valid")
        check_template(args.subject)
        args.text = check_template(args.body.read_text(encoding="utf-8-sig"))
        args.recipients = read_list(args.list)
        args.files = Notices(args.notices)
    except UnicodeDecodeError:
        parser.error(f"{args.body} is not saved as UTF-8")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if not args.dry_run:
        # Every run gets a new folder, so drafts from an earlier run are never mixed in.
        args.folder = args.output / f"{datetime.now():%Y%m%d-%H%M%S-%f}"
        try:
            args.folder.mkdir(parents=True)
        except OSError as error:
            parser.error(str(error))
    return args


def safe_cell(text):
    """Excel must not read a file name as a formula."""
    return f"'{text}" if text.startswith(("=", "+", "-", "@")) else text


def write_summary(folder, summary):
    text = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (folder / "summary.json").write_text(text, encoding="utf-8")


def make_drafts(args, checked, summary):
    """Writes the drafts and the report, and returns the result for each row."""
    results = []
    digits = max(4, len(str(checked[-1][0].line)))
    # If the run is stopped halfway, the summary still says that it is not finished.
    write_summary(args.folder, summary)
    with (args.folder / "report.csv").open("w", encoding="utf-8-sig", newline="") as file:
        report = csv.writer(file)
        report.writerow(["line", "company_no", "status", "notice", "reason"])
        for recipient, notice, reason in checked:
            status = "draft" if notice else "needs review"
            if notice:
                try:
                    write_draft(recipient, notice, args.subject, args.text, args.folder, args.sender, digits)
                except OSError:
                    notice, status, reason = None, "failed", "the draft could not be saved"
            results.append((recipient, notice, status, reason))
            # The report points to the line in the list, not to names or email addresses.
            number = clean_number(recipient.company_no) or ""
            report.writerow([recipient.line, number, status, safe_cell(notice.name) if notice else "", reason])
    return results


def main(arguments=None):
    args = read_arguments(arguments)
    started = datetime.now().astimezone()
    checked = check_all(args.recipients, args.files)
    used = {notice.name for _, notice, _ in checked if notice}
    summary = {
        "status": "not finished",
        "started": started.isoformat(timespec="seconds"),
        "finished": None,
        "people": len(checked),
        "drafts": 0,
        "needs_review": 0,
        "failed": 0,
        "notices_stopped": sorted(args.files.asked_for - used),
        "notices_nobody_gets": sorted({path.name for path in args.files.files} - args.files.asked_for),
    }
    if args.dry_run:
        results = [(r, notice, "draft" if notice else "needs review", reason) for r, notice, reason in checked]
    else:
        results = make_drafts(args, checked, summary)

    count = Counter(status for _, _, status, _ in results)
    ending = FAILED if count["failed"] else NEEDS_REVIEW if count["needs review"] else ALL_DRAFTED
    for status in ("draft", "needs review", "failed"):
        if count[status] or status != "failed":
            print(f"{count[status]:5}  {status}")
    if args.dry_run:
        for recipient, _, _, reason in results:
            if reason:
                print(f"Line {recipient.line}: {reason}")
    for name in summary["notices_stopped"]:
        print(f"Not attached: {name}")
    for name in summary["notices_nobody_gets"]:
        print(f"Nobody gets: {name}")
    if args.dry_run:
        print("Only a check. No files were made.")
        return ending
    summary |= {
        "status": ENDINGS[ending],
        "finished": datetime.now().astimezone().isoformat(timespec="seconds"),
        "drafts": count["draft"],
        "needs_review": count["needs review"],
        "failed": count["failed"],
    }
    write_summary(args.folder, summary)
    print(f"Drafts and report: {args.folder}")
    return ending


if __name__ == "__main__":
    sys.exit(main())
