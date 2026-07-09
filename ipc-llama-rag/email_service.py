"""
Email Service Module for Indian Legal Assistant
Sends OTP emails for password reset using SMTP (Gmail App Password by default).
"""
import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from dotenv import load_dotenv

# Load .env file so SMTP credentials are available
load_dotenv()

# ── Email Configuration ──
# Set these via environment variables or .env file
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")          # your-email@gmail.com
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")   # Gmail App Password (16-char)
SMTP_FROM_NAME = os.getenv("SMTP_FROM_NAME", "Indian Legal Assistant")


def _build_otp_html(otp: str) -> str:
    """Build a professional HTML email body for the OTP."""
    year = datetime.now().year
    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
</head>
<body style="margin:0;padding:0;background:#0d1b2a;font-family:'Segoe UI',Tahoma,Geneva,Verdana,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#0d1b2a;padding:40px 0;">
<tr><td align="center">
<table width="480" cellpadding="0" cellspacing="0" style="background:#1e3a5f;border-radius:16px;overflow:hidden;box-shadow:0 8px 32px rgba(0,0,0,0.3);">

  <!-- Header -->
  <tr><td style="padding:32px 32px 16px;text-align:center;">
    <h1 style="margin:0;color:#d4af37;font-size:22px;font-weight:700;">Indian Legal Assistant</h1>
    <p style="margin:8px 0 0;color:rgba(255,255,255,0.6);font-size:13px;">Password Reset Verification</p>
  </td></tr>

  <!-- Divider -->
  <tr><td style="padding:0 32px;"><hr style="border:none;border-top:1px solid rgba(255,255,255,0.1);"></td></tr>

  <!-- Body -->
  <tr><td style="padding:24px 32px;">
    <p style="color:#ffffff;font-size:15px;line-height:1.6;margin:0 0 20px;">
        You requested a password reset. Use the verification code below to proceed.
    </p>

    <!-- OTP Box -->
    <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:16px 0;">
      <div style="display:inline-block;background:rgba(212,175,55,0.12);border:2px solid #d4af37;border-radius:12px;padding:18px 40px;">
        <span style="font-size:36px;font-weight:700;letter-spacing:12px;color:#d4af37;font-family:monospace;">{otp}</span>
      </div>
    </td></tr>
    </table>

    <p style="color:rgba(255,255,255,0.7);font-size:13px;line-height:1.5;margin:20px 0 0;text-align:center;">
        This code expires in <b style="color:#d4af37;">10 minutes</b>.<br>
        If you did not request this, please ignore this email.
    </p>
  </td></tr>

  <!-- Footer -->
  <tr><td style="padding:20px 32px;background:rgba(0,0,0,0.2);text-align:center;">
    <p style="margin:0;color:rgba(255,255,255,0.4);font-size:11px;">
      &copy; {year} Indian Legal Assistant &bull; AI-Powered Legal Information
    </p>
  </td></tr>

</table>
</td></tr>
</table>
</body>
</html>
"""


def send_otp_email(to_email: str, otp: str) -> dict:
    """
    Send OTP email to the user.

    Returns:
        {"success": True} or {"success": False, "error": "..."}
    """
    if not SMTP_USER or not SMTP_PASSWORD:
        # Fallback: print OTP to console for dev/testing when no SMTP configured
        print(f"📧 [DEV MODE] OTP for {to_email}: {otp}")
        return {"success": True, "dev_mode": True}

    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = f"{SMTP_FROM_NAME} <{SMTP_USER}>"
        msg["To"] = to_email
        msg["Subject"] = "Password Reset OTP - Indian Legal Assistant"

        # Plain text fallback
        plain = (
            f"Your password reset OTP is: {otp}\n\n"
            f"This code expires in 10 minutes.\n"
            f"If you did not request this, please ignore this email.\n"
        )
        msg.attach(MIMEText(plain, "plain"))
        msg.attach(MIMEText(_build_otp_html(otp), "html"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, to_email, msg.as_string())

        print(f"✅ OTP email sent to {to_email}")
        return {"success": True}

    except smtplib.SMTPAuthenticationError:
        print(f"❌ SMTP auth failed. Check SMTP_USER / SMTP_PASSWORD.")
        return {"success": False, "error": "Email server authentication failed. Contact admin."}
    except Exception as e:
        print(f"❌ Email send failed: {e}")
        return {"success": False, "error": f"Failed to send email: {str(e)}"}


if __name__ == "__main__":
    # Quick test
    result = send_otp_email("test@example.com", "123456")
    print(result)
