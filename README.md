# PDF Mail Merge

[![Tests](https://github.com/KristofferM1996/pdf-mail-merge/actions/workflows/tests.yml/badge.svg)](https://github.com/KristofferM1996/pdf-mail-merge/actions/workflows/tests.yml)

**Makes one email draft per employee, with the PDF notice for the right company attached. 1,000 drafts take about two seconds.**

It never sends anything. A person looks at the drafts and sends them.

**Everything here is made up:** the companies, the people and the notices.

## [Make 1,000 drafts in your browser](https://kristofferm1996.github.io/pdf-mail-merge/)

Press the button and watch the clock. Then swap two PDFs, and see that nobody gets the wrong one. It is the real Python code, running in the browser.

| 1,000 people in 20 companies | Time |
|---|---|
| By hand, if one email takes 30 seconds | 8 hours 20 minutes |
| The program, PDFs of 201 kB | 5.7 seconds |
| **The program, the small example PDFs** | **1.5 seconds** |

The times for the program were measured on my own PC, and include starting Python. Afterwards, all 1,000 drafts were opened again to check that the PDF names the person's company. The 30 seconds are an assumption.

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
| Checked that the file existed | Also checks that the PDF names the right company |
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

The drafts are `.eml` files in a new folder under `output/`, together with a report.

### See what it stops

A second list has mistakes on purpose, to show what the program refuses to attach:

```
python -m notices data/recipients-with-mistakes.csv data/notices-with-mistakes
```

| Line | Reason |
|---|---|
| 7 | the email address is not valid |
| 8 | the notice does not name the company |
| 9 | there are 2 notices for the company |
| 10 | there is no notice for the company |
| 11 and 12 | the email address is in the list more than once |
| 13 | missing email |

The program also lists notices that nobody gets, because that can mean someone is missing from the list.

## Choices worth explaining

**The program looks inside the PDF.** A file can have the wrong name. The company number and the company name must both be in the text, or nobody in that company gets a draft.

**It never picks between two files.** If a notice was downloaded twice, one of them may be old. A person has to decide.

**Company 200 does not match company 2001.** The number must stand alone in the file name.

**Every run gets its own folder.** Old drafts are never mixed with new ones.

**The report has line numbers, not names or email addresses.** The drafts do contain personal data, so with real people the output folder must be stored safely and deleted afterwards.

## Tests

```
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest
```

There are 23 tests. They read the drafts back and check that each person has the right file, also for the list of 1,000 people.

## Limits

- Making the drafts is fast, but a person still has to look at them and send them. `scripts/time_big_list.py` repeats the measurement.
- A scanned PDF without text cannot be checked, so it goes to review.
- The drafts are marked so that classic Outlook on Windows should open them as unsent. The tests read the files, but opening them in Outlook has not been tested.
- It cannot tell whether the notice itself is correct or up to date.
- For regular use, a system that sends the notices directly would be better.

The code was written with AI coding agents. [MIT licence](LICENSE).
