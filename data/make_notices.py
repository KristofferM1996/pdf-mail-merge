"""Makes the example notices. Everything in them is made up."""

from pathlib import Path


def make_pdf(path, lines):
    # These three characters have a meaning in a PDF, so they get a backslash in front.
    safe = [line.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)") for line in lines]
    text = "".join(f"({line}) Tj T* " for line in safe)
    content = f"BT /F1 14 Tf 24 TL 72 760 Td {text}ET".encode("cp1252")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    pdf, places = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        places.append(len(pdf))
        pdf += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    start = len(pdf)
    pdf += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % place for place in places)
    pdf += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % start
    Path(path).write_bytes(pdf)


def make_notice(path, company_no, company):
    lines = ["Notice to employees", f"Company: {company}", f"Company number: {company_no}", "This is an example."]
    make_pdf(path, lines)


if __name__ == "__main__":
    folder = Path(__file__).parent / "notices"
    folder.mkdir(exist_ok=True)
    make_notice(folder / "2001 notice.pdf", "2001", "Fjordbris AS")
    make_notice(folder / "2002 notice.pdf", "2002", "Nordlys Verksted AS")
    make_notice(folder / "2003 notice.pdf", "2003", "Solsiden Drift AS")
    make_notice(folder / "2004 notice.pdf", "2004", "Bølgen Kafé AS")

    folder = Path(__file__).parent / "notices-with-mistakes"
    folder.mkdir(exist_ok=True)
    make_notice(folder / "2001 notice.pdf", "2001", "Fjordbris AS")
    make_notice(folder / "2002 notice.pdf", "2002", "Nordlys Verksted AS")
    make_notice(folder / "2003 notice.pdf", "2001", "Fjordbris AS")  # wrong contents, on purpose
    make_notice(folder / "2004 notice.pdf", "2004", "Bølgen Kafé AS")
    make_notice(folder / "2004 notice (1).pdf", "2004", "Bølgen Kafé AS")  # downloaded twice, on purpose
    make_notice(folder / "2006 notice.pdf", "2006", "Ubrukt Eksempel AS")  # nobody on the list works here
