# PDF Mail Merge

[![Tests](https://github.com/KristofferM1996/pdf-mail-merge/actions/workflows/tests.yml/badge.svg)](https://github.com/KristofferM1996/pdf-mail-merge/actions/workflows/tests.yml)

**Makes one email draft per employee, with the PDF notice for the right company attached. 1,000 drafts take about a second and a half.**

It never sends anything. A person looks at the drafts and sends them.

**Everything here is made up:** the companies, the people and the notices.

## [Make 1,000 drafts in your browser](https://kristofferm1996.github.io/pdf-mail-merge/)

Press the button and watch the clock. Then swap two PDFs, lock one or use one from another company, and see that nobody gets the wrong one. It is the real Python code, running in the browser.

| 1,000 people in 20 companies | Time |
|---|---|
| By hand, if one email takes 30 seconds | 8 hours 20 minutes |
| The program, PDFs of 201 kB | 5.4 seconds |
| **The program, the small example PDFs** | **1.4 seconds** |

The times for the program were measured on my own PC, and include starting Python. Afterwards, all 1,000 drafts were opened again to check that the PDF is for the person's company. The 30 seconds are an assumption.

![One draft with the right notice attached, and the report for the whole list](docs/draft-and-report.png)

*The contents of one draft, and the report from the example list. This is not a picture of an email program.*

`Python` · `PDF` · `email (.eml)` · `pytest` · `GitHub Actions`

## The problem

Several companies each have their own PDF notice, and every employee must get the one for their company. Attaching the files by hand is slow. The worst mistake is not a missing email, but a notice that goes to people in the wrong company.

## Where it comes from

I made the first version in my own time, and it was then used at work. It was a short VBA macro in Outlook, combined with mail merge in Word. It attached the PDF when an email was sent, and stopped the email if the file was missing.

It worked, but it had weaknesses:

| First version | This version |
|---|---|
| The file name was written in the code and had to be changed for each company | Finds the notice from the company number |
| Checked that the file existed | Also checks the company name and number inside the PDF |
| Attached the file while the email was being sent | Makes drafts that can be checked first |
| Stopped all other emails while it was turned on | Runs on its own, outside Outlook |

This version is new code in Python. It contains no data or files from any employer.

## Try it

You need Python 3.12 or newer.

```
git clone https://github.com/KristofferM1996/pdf-mail-merge.git
cd pdf-mail-merge
python -m pip install -r requirements.txt
python -m notices data/recipients.csv data/notices
```

The example list has 12 rows. Eleven become drafts, and one is left for a person because the company has no notice:

```
   11  draft
    1  needs review
```

To run the 1,000 people yourself:

```
python -m notices data/recipients-1000.csv data/notices-1000
```

The drafts are `.eml` files in a new folder under `output/`, together with `report.csv`, which has one row per person, and `summary.json`, which says when the run started and finished and how it went.

Useful options:

| Option | What it does |
|---|---|
| `--dry-run` | Checks the list and the PDFs, and makes no files |
| `--subject "Notice for {company}"` | Another subject. `{name}` and `{company}` are filled in |
| `--body my-text.txt` | Another text, with the same two fields |
| `--from hr@example.com` | The address the drafts are from |
| `--output folder` | Another place for the drafts |

The program returns 0 when everybody got a draft, 3 when a person has to look at some of the rows, 2 when it could not start, and 1 when drafts could not be saved.

### What the files must look like

**The list** is a CSV file with the columns `name`, `email`, `company_no` and `company`, in any order. Commas, semicolons and tabs all work. In Excel, save it as *CSV UTF-8*.

**The notices** are PDFs with the company number in the file name, like `2001 notice.pdf`. Inside, each must have these two lines:

```
Company: Fjordbris AS
Company number: 2001
```

### See what it stops

A second list has mistakes on purpose, to show what the program refuses to attach:

```
python -m notices data/recipients-with-mistakes.csv data/notices-with-mistakes
```

| Line | Reason |
|---|---|
| 7 | the email address is not valid |
| 8 | the notice has another company number |
| 9 | there are 2 notices for the company |
| 10 | there is no notice for the company |
| 11 and 12 | the email address is in the list more than once |
| 13 | missing email |

The program also lists notices that were not attached, and notices that nobody gets. The last ones can mean that someone is missing from the list.

## Choices worth explaining

**The program looks inside the PDF.** A file can have the wrong name. The lines `Company:` and `Company number:` must match the list exactly, or nobody in that company gets a draft. It is not enough that the name is somewhere in the text, because a notice can mention other companies.

**It attaches exactly what it checked.** Each PDF is read once. If the file is replaced during the run, the new one is not used.

**A list that can be misunderstood is refused.** Two columns with the same name or a stray quotation mark could give people the wrong details, so the program stops before it makes any drafts.

**It never picks between two files.** If a notice was downloaded twice, one of them may be old. A person has to decide.

**Company 200 does not match company 2001.** The number must stand alone in the file name, and dates are ignored.

**Every run gets its own folder.** Old drafts are never mixed with new ones.

**The report has line numbers, not names or email addresses.** The drafts do contain personal data, so with real people the output folder must be stored safely and deleted afterwards.

## Tests

```
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest
```

There are 91 tests. They read the drafts back and check that each person has the right file, also for the list of 1,000 people.

## Limits

- Making the drafts is fast, but a person still has to look at them and send them. `scripts/time_big_list.py` repeats the measurement.
- A scanned PDF without text, or a PDF without the two lines, cannot be checked, so it goes to review.
- Email addresses with letters like ø before the @ go to review. After the @ they work.
- The drafts are marked so that classic Outlook on Windows should open them as unsent. The tests read the files, but opening them in Outlook has not been tested.
- It cannot tell whether the notice itself is correct or up to date.
- For regular use, a system that sends the notices directly would be better.

The code was written with AI coding agents. [MIT licence](LICENSE).
