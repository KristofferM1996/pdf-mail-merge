"""Writes emails as draft files. Nothing in this program can send an email."""

from email.message import EmailMessage
from email.policy import SMTP


def write_draft(recipient, notice, subject, body, folder):
    message = EmailMessage(policy=SMTP)
    message["To"] = recipient.email
    message["Subject"] = subject
    message["X-Unsent"] = "1"  # makes Outlook for Windows open the file as a draft
    message.set_content(body.replace("{name}", recipient.name).replace("{company}", recipient.company))
    message.add_attachment(notice.read_bytes(), maintype="application", subtype="pdf", filename=notice.name)
    path = folder / f"line-{recipient.line:04}.eml"
    path.write_bytes(message.as_bytes())
    return path
