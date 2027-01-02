"""Writes emails as draft files. Nothing in this program can send an email."""

import re
from email.message import EmailMessage
from email.policy import SMTP

from .check import clean_email

FIELDS = ("name", "company")


def check_template(text):
    """Stops a misspelled field like {Name} before it reaches an email."""
    unknown = sorted(set(re.findall(r"\{\s*\w*\s*\}", text)) - {f"{{{field}}}" for field in FIELDS})
    if unknown:
        raise ValueError(f"Unknown field: {', '.join(unknown)}. Use {{name}} or {{company}}")
    return text


def fill(text, recipient):
    # Both fields are filled in at the same time, so a name is never searched for fields.
    return re.sub(r"\{(name|company)\}", lambda field: getattr(recipient, field[1]), text)


def write_draft(recipient, notice, subject, body, folder, sender=None, digits=4):
    message = EmailMessage(policy=SMTP)
    if sender:
        message["From"] = clean_email(sender)
    message["To"] = clean_email(recipient.email)
    message["Subject"] = fill(subject, recipient)
    message["X-Unsent"] = "1"  # makes Outlook for Windows open the file as a draft
    message.set_content(fill(body, recipient))
    message.add_attachment(notice.data, maintype="application", subtype="pdf", filename=notice.name)
    path = folder / f"line-{recipient.line:0{digits}}.eml"
    try:
        path.write_bytes(message.as_bytes())
    except OSError:
        path.unlink(missing_ok=True)  # half a draft must not look like a finished one
        raise
    return path
