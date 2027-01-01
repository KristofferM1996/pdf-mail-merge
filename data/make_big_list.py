"""Makes 1000 made-up people in 20 made-up companies, with one notice per company. The same every time."""

import csv
import random
from pathlib import Path

from make_notices import make_notice

DATA = Path(__file__).parent
FIRST = "Nora Emil Ingrid Jonas Sara Oskar Maja Filip Thea Lukas Ella Noah Sofie Henrik Amalie Jakob Leah Aksel".split()
LAST = "Eksempel Testmann Prøve Demodal Fiktiv Mønster Øvelse Utkast Skisse Kladd Modell Påfunn".split()
# The number of employees adds up to 1000.
COMPANIES = {
    "Fjordbris AS": 84, "Nordlys Verksted AS": 77, "Solsiden Drift AS": 73, "Bølgen Kafé AS": 31,
    "Furua Bygg AS": 88, "Lyngheia Kantine AS": 42, "Tindebrus AS": 56, "Måken Transport AS": 69,
    "Granli Renhold AS": 92, "Elvebredden Hotell AS": 64, "Skarven Regnskap AS": 18, "Havgløtt Fisk AS": 47,
    "Kvistheim Trelast AS": 39, "Solbakken Bakeri AS": 27, "Vindfang Elektro AS": 53, "Morild Design AS": 12,
    "Steinrøysa Anlegg AS": 61, "Blåbærlia Barnehage AS": 24, "Uværsvika Båt AS": 21, "Hundremeter Lager AS": 22,
}  # fmt: skip


def main():
    pick = random.Random(1000)  # noqa: S311
    folder = DATA / "notices-1000"
    folder.mkdir(exist_ok=True)
    places = []
    for company_no, (company, employees) in enumerate(COMPANIES.items(), 3001):
        make_notice(folder / f"{company_no} notice.pdf", str(company_no), company)
        places += [(company_no, company)] * employees
    pick.shuffle(places)
    with (DATA / "recipients-1000.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["name", "email", "company_no", "company"])
        for number, place in enumerate(places, 1):
            writer.writerow([f"{pick.choice(FIRST)} {pick.choice(LAST)}", f"person{number}@example.com", *place])


if __name__ == "__main__":
    main()
