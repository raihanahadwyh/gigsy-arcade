import smtplib
from email.message import EmailMessage

import config
from shared.arcade import setting
from shared.logs import log_event


def mail_enabled():
    return bool(setting("SMTP_HOST", ""))


def send_reset(email, token):
    if not mail_enabled():
        log_event("info", "reset_mail_skipped", reason="mail_off")
        return False
    message = EmailMessage()
    message["Subject"] = "Reset your Gigsy password"
    message["From"] = setting("MAIL_FROM", "Gigsy <no-reply@gigsy.local>")
    message["To"] = email
    link = f"{config.SITE_URL}/reset#token={token}"
    message.set_content(
        "Hi from Gigsy City!\n\n"
        f"Someone asked to reset the password for this account. Open this link within {config.RESET_MINUTES} minutes:\n\n"
        f"{link}\n\nIf this wasn't you, you can ignore this email. The link works once.\n\nMayor Pip"
    )
    port = int(setting("SMTP_PORT", "1025"))
    user, password = setting("SMTP_USER", ""), setting("SMTP_PASSWORD", "")
    with smtplib.SMTP(setting("SMTP_HOST"), port, timeout=10) as smtp:
        if port in (587, 465) or setting("SMTP_STARTTLS", "") == "true":
            smtp.starttls()
        if user:
            smtp.login(user, password)
        smtp.send_message(message)
    log_event("info", "reset_mail_sent")
    return True
