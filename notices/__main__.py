import argparse
import csv
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from .check import check_all, read_list
from .drafts import write_draft


def main(arguments=None):
    parser = argparse.ArgumentParser(prog="notices", description="Make email drafts with the right notice attached")
    parser.add_argument("list", type=Path, help="CSV file with name, email, company_no and company")
    parser.add_argument("notices", type=Path, help="folder with one PDF per company")
    parser.add_argument("--body", type=Path, default=Path("data/body.txt"), help="text with {name} and {company}")
    parser.add_argument("--subject", default="Notice to employees")
    parser.add_argument("--output", type=Path, default=Path("output"))
    args = parser.parse_args(arguments)
    try:
        recipients = read_list(args.list)
        body = args.body.read_text(encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if not args.notices.is_dir():
        parser.error(f"{args.notices} is not a folder")

    # Every run gets a new folder, so drafts from an earlier run are never mixed in.
    folder = args.output / f"{datetime.now():%Y%m%d-%H%M%S-%f}"
    folder.mkdir(parents=True)
    checked = check_all(recipients, args.notices)
    with (folder / "report.csv").open("w", encoding="utf-8-sig", newline="") as file:
        report = csv.writer(file)
        report.writerow(["line", "company_no", "status", "notice", "reason"])
        for recipient, notice, reason in checked:
            if notice:
                write_draft(recipient, notice, args.subject, body, folder)
            status = "draft" if notice else "needs review"
            # The report points to the line in the list, not to names or email addresses.
            report.writerow([recipient.line, recipient.company_no, status, notice.name if notice else "", reason])

    for status, number in Counter("draft" if notice else "needs review" for _, notice, _ in checked).items():
        print(f"{number:5}  {status}")
    used = {notice for _, notice, _ in checked if notice}
    for path in sorted(set(args.notices.glob("*.pdf")) - used):
        print(f"Not used: {path.name}")
    print(f"Drafts and report: {folder}")


if __name__ == "__main__":
    sys.exit(main())
