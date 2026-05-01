import smtplib
import imaplib
import email
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email.mime.application import MIMEApplication
from email.header import decode_header
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", 465))
IMAP_HOST = os.getenv("IMAP_HOST")
IMAP_PORT = int(os.getenv("IMAP_PORT", 993))
EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")
EMAIL_FROM = os.getenv("EMAIL_FROM")


def send_email(to, subject, body, html=False, attachments=None):
    msg = MIMEMultipart("mixed")
    msg["From"] = EMAIL_FROM
    msg["To"] = to if isinstance(to, str) else ", ".join(to)
    msg["Subject"] = subject

    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(body, "html" if html else "plain", "utf-8"))
    msg.attach(alt)

    for path in (attachments or []):
        p = Path(path)
        with open(p, "rb") as f:
            part = MIMEApplication(f.read(), Name=p.name)
        part["Content-Disposition"] = f'attachment; filename="{p.name}"'
        msg.attach(part)

    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as server:
        server.login(EMAIL_USER, EMAIL_PASS)
        recipients = [to] if isinstance(to, str) else to
        server.sendmail(EMAIL_FROM, recipients, msg.as_string())

    files = [Path(a).name for a in (attachments or [])]
    print(f"Correo enviado a: {msg['To']}" + (f" | Adjuntos: {', '.join(files)}" if files else ""))


def _decode_header_value(value):
    parts = decode_header(value)
    decoded = []
    for part, charset in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(part)
    return "".join(decoded)


def list_inbox(limit=10, folder="INBOX"):
    with imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT) as mail:
        mail.login(EMAIL_USER, EMAIL_PASS)
        mail.select(folder)

        _, data = mail.search(None, "ALL")
        ids = data[0].split()
        ids = ids[-limit:][::-1]

        messages = []
        for uid in ids:
            _, msg_data = mail.fetch(uid, "(RFC822)")
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)

            subject = _decode_header_value(msg.get("Subject", "(sin asunto)"))
            from_addr = _decode_header_value(msg.get("From", ""))
            date = msg.get("Date", "")

            body = ""
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/plain":
                        body = part.get_payload(decode=True).decode("utf-8", errors="replace")
                        break
            else:
                body = msg.get_payload(decode=True).decode("utf-8", errors="replace")

            messages.append({
                "uid": uid.decode(),
                "from": from_addr,
                "subject": subject,
                "date": date,
                "body": body[:500],
            })

        return messages


def print_inbox(limit=10, folder="INBOX"):
    messages = list_inbox(limit=limit, folder=folder)
    if not messages:
        print("No hay mensajes.")
        return
    for i, m in enumerate(messages, 1):
        print(f"\n{'='*60}")
        print(f"#{i} | {m['date']}")
        print(f"De:  {m['from']}")
        print(f"Asunto: {m['subject']}")
        print(f"---")
        print(m["body"])
    print(f"\n{'='*60}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Uso:")
        print("  python email_client.py inbox [cantidad]")
        print("  python email_client.py send <destino> <asunto> <mensaje>")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "inbox":
        limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        print_inbox(limit=limit)

    elif cmd == "send":
        if len(sys.argv) < 5:
            print("Uso: python email_client.py send <destino> <asunto> <mensaje>")
            sys.exit(1)
        to = sys.argv[2]
        subject = sys.argv[3]
        body = sys.argv[4]
        send_email(to, subject, body)
