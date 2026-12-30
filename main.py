# main.py — TG BANNER + TG UNBANNER (final: /admin command + inline buttons)
# pip install python-telegram-bot requests
# Run: python main.py

import os
import io
import csv
import time
import json
import random
import string
import sqlite3
import asyncio
import smtplib
import threading
from datetime import datetime, timedelta
from email.message import EmailMessage
from http.server import HTTPServer, BaseHTTPRequestHandler

import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, filters, ContextTypes
)

# ============================================================
# CONFIG
# ============================================================
BOT_TOKEN = os.getenv("BOT_TOKEN", "9230740823:AAECsMu5oerGCQr85P2Prv3iXK9v6ibpwKI")
OWNER_ID = 8723095427
OWNER_USERNAME = "@cyberrax"
GC_CHAT_ID = -1002250505934
GC_THREAD_ID = 5556560369

DB_PATH = "bot.db"
BOT_NAME = "TG BANNER"

DAILY_PER_EMAIL_LIMIT = 500
MAX_REPEAT_PER_EMAIL_PER_USER = 5
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_TIMEOUT = 30
PAYMENT_API = "https://autopay-anuragxanu-nothing.vercel.app/api/verify"
DAILY_EXPORT_HOUR = 21

# ============================================================
# DUMMY HTTP SERVER (Render Web Service ke liye — port binding)
# ============================================================
class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")
    def log_message(self, *args):
        pass

def _run_health_server():
    port = int(os.getenv("PORT", 10000))
    try:
        HTTPServer(("0.0.0.0", port), _HealthHandler).serve_forever()
    except Exception:
        pass

threading.Thread(target=_run_health_server, daemon=True).start()

# ============================================================
# TEMPLATES
# ============================================================
SERVICES = {
    "instaban": {
        "label": "📸 Insta Ban",
        "action": "ban",
        "emails": {
            "abuse@instagram.com": {
                "name": "Abuse Report",
                "subject": "Report Instagram account @[username] for abuse",
                "body": (
                    "Dear Instagram Abuse Team,\n\n"
                    "I am reporting an Instagram account that is engaged in abusive behavior "
                    "and violates Instagram's Community Guidelines.\n\n"
                    "Reported account: @[username]\n"
                    "Profile link: https://instagram.com/[username]\n"
                    "Violation type: [reason]\n"
                    "Details: [description]\n\n"
                    "Please review this account and take appropriate action.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "phish@instagram.com": {
                "name": "Phishing Report",
                "subject": "Phishing/Scam report for Instagram account @[username]",
                "body": (
                    "Dear Instagram Phishing Team,\n\n"
                    "I am reporting an Instagram account that appears to be involved in "
                    "phishing or scam activity.\n\n"
                    "Reported account: @[username]\n"
                    "Profile link: https://instagram.com/[username]\n"
                    "Phishing/scam details: [description]\n"
                    "Reason: [reason]\n\n"
                    "Please investigate and remove this account if confirmed.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "security@instagram.com": {
                "name": "Security Report",
                "subject": "Security concern regarding Instagram account @[username]",
                "body": (
                    "Dear Instagram Security Team,\n\n"
                    "I am reporting an Instagram account that poses a security risk to users.\n\n"
                    "Reported account: @[username]\n"
                    "Profile link: https://instagram.com/[username]\n"
                    "Security concern: [description]\n"
                    "Reason: [reason]\n\n"
                    "Please review this account for security violations.\n\n"
                    "Thank you,\n[date]"
                ),
            },
        },
    },
    "instaunban": {
        "label": "🔄 Insta Unban",
        "action": "unban",
        "emails": {
            "support@instagram.com": {
                "name": "Support Appeal",
                "subject": "Appeal for Suspended Instagram Account @[username]",
                "body": (
                    "Dear Instagram Support Team,\n\n"
                    "My Instagram account @[username] was recently suspended without a clear reason. "
                    "I believe this may have been a mistake as I have always followed Instagram's Community Guidelines.\n\n"
                    "Account: @[username]\n"
                    "Details: [description]\n\n"
                    "Please review my account and restore access.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "appeals@instagram.com": {
                "name": "Formal Appeal",
                "subject": "Formal appeal — Instagram account @[username]",
                "body": (
                    "Dear Instagram Appeals Team,\n\n"
                    "I am submitting a formal appeal for my Instagram account @[username] which was suspended.\n\n"
                    "Account: @[username]\n"
                    "Appeal reason: [description]\n\n"
                    "I request a manual review of my account and a restoration of access.\n\n"
                    "Thank you,\n[date]"
                ),
            },
        },
    },
    "tgban": {
        "label": "🚫 TG Ban",
        "action": "ban",
        "emails": {
            "abuse@telegram.org": {
                "name": "Abuse Report",
                "subject": "Report Telegram account @[username] for abuse",
                "body": (
                    "Dear Telegram Abuse Team,\n\n"
                    "I am reporting a Telegram account/channel/group that is engaged in abuse or illegal activity.\n\n"
                    "Reported account: @[username] / [link]\n"
                    "Violation type: [reason]\n"
                    "Description: [description]\n\n"
                    "Please review and take appropriate action.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "spam@telegram.org": {
                "name": "Spam Report",
                "subject": "Spam report for Telegram account @[username]",
                "body": (
                    "Dear Telegram Spam Team,\n\n"
                    "I am reporting a Telegram account that is sending spam or unwanted messages.\n\n"
                    "Reported account: @[username] / [link]\n"
                    "Spam details: [description]\n"
                    "Reason: [reason]\n\n"
                    "Please review this account.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "stopCA@telegram.org": {
                "name": "CSAM Report",
                "subject": "CSAM report for Telegram account @[username]",
                "body": (
                    "Dear Telegram Child Safety Team,\n\n"
                    "I am reporting a Telegram account that is involved in child abuse material or exploitation.\n\n"
                    "Reported account: @[username] / [link]\n"
                    "Details: [description]\n"
                    "Reason: [reason]\n\n"
                    "Please take immediate action.\n\n"
                    "Thank you,\n[date]"
                ),
            },
        },
    },
    "tgunban": {
        "label": "🔓 TG Unban",
        "action": "unban",
        "emails": {
            "recover@telegram.org": {
                "name": "Recovery Appeal",
                "subject": "Appeal for Banned Telegram Account @[username]",
                "body": (
                    "Dear Telegram Recovery Team,\n\n"
                    "My Telegram account @[username] was recently banned/suspended without a clear reason.\n\n"
                    "Account: @[username]\n"
                    "Details: [description]\n\n"
                    "Please review my account and restore access.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "support@telegram.org": {
                "name": "Support Appeal",
                "subject": "Support appeal for Telegram account @[username]",
                "body": (
                    "Dear Telegram Support Team,\n\n"
                    "My Telegram account @[username] was recently restricted. I request a review.\n\n"
                    "Account: @[username]\n"
                    "Details: [description]\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "login@telegram.org": {
                "name": "Login Issue Appeal",
                "subject": "Login issue — Telegram account @[username]",
                "body": (
                    "Dear Telegram Login Team,\n\n"
                    "I am unable to log in to my Telegram account @[username] due to a restriction.\n\n"
                    "Account: @[username]\n"
                    "Details: [description]\n\n"
                    "Please assist in restoring access.\n\n"
                    "Thank you,\n[date]"
                ),
            },
        },
    },
    "snapban": {
        "label": "👻 Snap Ban",
        "action": "ban",
        "emails": {
            "safety@snapchat.com": {
                "name": "Safety Report",
                "subject": "Safety report for Snapchat account [username]",
                "body": (
                    "Dear Snapchat Safety Team,\n\n"
                    "I am reporting a Snapchat account that is violating Snapchat's Community Guidelines.\n\n"
                    "Reported account: [username]\n"
                    "Violation type: [reason]\n"
                    "Details: [description]\n\n"
                    "Please review this account.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "support@snapchat.com": {
                "name": "Support Report",
                "subject": "Support report for Snapchat account [username]",
                "body": (
                    "Dear Snapchat Support Team,\n\n"
                    "I am reporting a Snapchat account for policy violations.\n\n"
                    "Reported account: [username]\n"
                    "Details: [description]\n"
                    "Reason: [reason]\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "report@snapchat.com": {
                "name": "General Report",
                "subject": "Report Snapchat account [username]",
                "body": (
                    "Dear Snapchat Report Team,\n\n"
                    "I am reporting a Snapchat account.\n\n"
                    "Reported account: [username]\n"
                    "Details: [description]\n"
                    "Reason: [reason]\n\n"
                    "Thank you,\n[date]"
                ),
            },
        },
    },
    "snapunban": {
        "label": "🔄 Snap Unban",
        "action": "unban",
        "emails": {
            "support@snapchat.com": {
                "name": "Support Appeal",
                "subject": "Appeal for Suspended Snapchat Account [username]",
                "body": (
                    "Dear Snapchat Support Team,\n\n"
                    "My Snapchat account [username] was recently suspended without a clear reason.\n\n"
                    "Account: [username]\n"
                    "Details: [description]\n\n"
                    "Please review and restore access.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "appeals@snapchat.com": {
                "name": "Formal Appeal",
                "subject": "Formal appeal — Snapchat account [username]",
                "body": (
                    "Dear Snapchat Appeals Team,\n\n"
                    "I am submitting a formal appeal for my Snapchat account [username].\n\n"
                    "Account: [username]\n"
                    "Appeal reason: [description]\n\n"
                    "Please review and restore access.\n\n"
                    "Thank you,\n[date]"
                ),
            },
        },
    },
    "wpban": {
        "label": "💬 WP Ban",
        "action": "ban",
        "emails": {
            "support@support.whatsapp.com": {
                "name": "Support Report",
                "subject": "Report WhatsApp account [username] for policy violation",
                "body": (
                    "Dear WhatsApp Support Team,\n\n"
                    "I am reporting a WhatsApp account that is violating WhatsApp's Terms of Service.\n\n"
                    "Reported account: [username]\n"
                    "Violation type: [reason]\n"
                    "Details: [description]\n\n"
                    "Please review this account.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "abuse@whatsapp.com": {
                "name": "Abuse Report",
                "subject": "Abuse report for WhatsApp account [username]",
                "body": (
                    "Dear WhatsApp Abuse Team,\n\n"
                    "I am reporting a WhatsApp account for abusive behavior.\n\n"
                    "Reported account: [username]\n"
                    "Details: [description]\n"
                    "Reason: [reason]\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "security@whatsapp.com": {
                "name": "Security Report",
                "subject": "Security report for WhatsApp account [username]",
                "body": (
                    "Dear WhatsApp Security Team,\n\n"
                    "I am reporting a WhatsApp account for security violations.\n\n"
                    "Reported account: [username]\n"
                    "Details: [description]\n"
                    "Reason: [reason]\n\n"
                    "Thank you,\n[date]"
                ),
            },
        },
    },
    "wpunban": {
        "label": "🔄 WP Unban",
        "action": "unban",
        "emails": {
            "support@support.whatsapp.com": {
                "name": "Support Appeal",
                "subject": "Appeal for Suspended WhatsApp Account [username]",
                "body": (
                    "Dear WhatsApp Support Team,\n\n"
                    "My WhatsApp account [username] was recently suspended without a clear reason.\n\n"
                    "Account: [username]\n"
                    "Details: [description]\n\n"
                    "Please review and restore access.\n\n"
                    "Thank you,\n[date]"
                ),
            },
            "appeals@whatsapp.com": {
                "name": "Formal Appeal",
                "subject": "Formal appeal — WhatsApp account [username]",
                "body": (
                    "Dear WhatsApp Appeals Team,\n\n"
                    "I am submitting a formal appeal for my WhatsApp account [username].\n\n"
                    "Account: [username]\n"
                    "Appeal reason: [description]\n\n"
                    "Please review and restore access.\n\n"
                    "Thank you,\n[date]"
                ),
            },
        },
    },
}

def get_all_emails(service):
    return list(SERVICES[service]["emails"].keys())

def get_template(service, email):
    return SERVICES[service]["emails"].get(email)

# ============================================================
# DATABASE
# ============================================================
def db():
    conn = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def db_init():
    conn = db()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        uid TEXT PRIMARY KEY, username TEXT, first_name TEXT,
        credits INTEGER DEFAULT 0, referrals INTEGER DEFAULT 0,
        referred_by TEXT, sub_expires TEXT,
        daily_reports INTEGER DEFAULT 0, daily_reset TEXT,
        is_admin INTEGER DEFAULT 0, gmail_credits_claimed INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS global_emails (
        email TEXT PRIMARY KEY, app_password TEXT, added_at TEXT,
        enabled INTEGER DEFAULT 1, last_used TEXT
    );
    CREATE TABLE IF NOT EXISTS user_emails (
        uid TEXT, email TEXT, app_password TEXT, added_at TEXT,
        PRIMARY KEY (uid, email)
    );
    CREATE TABLE IF NOT EXISTS subscriptions (
        sid TEXT PRIMARY KEY, name TEXT, price INTEGER,
        days INTEGER, reports_limit INTEGER, qr TEXT
    );
    CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS redeem_codes (
        code TEXT PRIMARY KEY, credits INTEGER, max_uses INTEGER,
        uses INTEGER DEFAULT 0, used_by TEXT
    );
    CREATE TABLE IF NOT EXISTS blocked (uid TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS used_utrs (
        utr TEXT PRIMARY KEY, uid TEXT, sid TEXT,
        amount INTEGER, used_at TEXT
    );
    CREATE TABLE IF NOT EXISTS repeat_counts (
        uid TEXT, email TEXT, count INTEGER DEFAULT 0,
        PRIMARY KEY (uid, email)
    );
    CREATE TABLE IF NOT EXISTS sent_emails (
        id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT, service TEXT,
        to_email TEXT, from_email TEXT, subject TEXT,
        status TEXT, sent_at TEXT
    );
    CREATE TABLE IF NOT EXISTS daily_email_usage (
        email TEXT, day TEXT, count INTEGER DEFAULT 0,
        PRIMARY KEY (email, day)
    );
    CREATE TABLE IF NOT EXISTS email_health (
        email TEXT PRIMARY KEY, ok_count INTEGER DEFAULT 0,
        fail_count INTEGER DEFAULT 0, last_ok TEXT, last_fail TEXT
    );
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, admin_uid TEXT,
        action TEXT, target TEXT, details TEXT, created_at TEXT
    );
    """)
    conn.commit()
    conn.close()

db_init()

DEFAULT_SETTINGS = {
    "force_join_channels": "[]",
    "signup_bonus": "2",
    "referral_credits": "4",
    "guide_text": "Welcome! TG BANNER + TG UNBANNER service.",
    "guide_videos": "[]",
    "gmail_allowed_for_users": "1",
    "gmail_add_credits": "5",
    "daily_per_email_limit": "500",
    "max_repeat_per_email_per_user": "5",
    "about_text": (
        "TG BANNER + TG UNBANNER — how our service works:\n\n"
        "1) Pick a service (Insta Ban/Unban, TG Ban/Unban, Snap Ban/Unban, WP Ban/Unban)\n"
        "2) Choose recipient mode: single email, all emails (rotate), or custom template\n"
        "3) Each recipient email has its own template (subject+body)\n"
        "4) Fill target username/link/reason + optional screenshot\n"
        "5) Choose quantity — sent from your email pool\n"
        "6) Per Gmail max 500 emails/day\n"
        "7) Credits required per report. Buy subscription or redeem code."
    ),
}

def load_settings():
    conn = db()
    c = conn.cursor()
    c.execute("SELECT key, value FROM settings")
    rows = {r["key"]: r["value"] for r in c.fetchall()}
    conn.close()
    out = {}
    for k, default in DEFAULT_SETTINGS.items():
        raw = rows.get(k, default)
        try:
            out[k] = json.loads(raw)
        except Exception:
            out[k] = raw
    return out

def save_setting(key, value):
    conn = db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO settings (key,value) VALUES (?,?) "
        "ON CONFLICT(key) DO UPDATE SET value=?",
        (key, json.dumps(value), json.dumps(value))
    )
    conn.commit()
    conn.close()

settings = load_settings()

# ============================================================
# DB HELPERS
# ============================================================
def load_global_emails():
    conn = db()
    c = conn.cursor()
    c.execute("SELECT email, app_password FROM global_emails WHERE enabled=1")
    d = {r["email"]: r["app_password"] for r in c.fetchall()}
    conn.close()
    return d

def load_user_emails(uid):
    conn = db()
    c = conn.cursor()
    c.execute("SELECT email, app_password FROM user_emails WHERE uid=?", (str(uid),))
    d = {r["email"]: r["app_password"] for r in c.fetchall()}
    conn.close()
    return d

def user_email_pool(uid):
    pool = load_global_emails()
    pool.update(load_user_emails(uid))
    return pool

def track_user(update):
    uid = str(update.effective_user.id)
    conn = db()
    c = conn.cursor()
    c.execute("SELECT 1 FROM users WHERE uid=?", (uid,))
    if not c.fetchone():
        c.execute(
            "INSERT INTO users (uid, username, first_name, credits, daily_reset) VALUES (?,?,?,?,?)",
            (uid, update.effective_user.username or "", update.effective_user.first_name or "",
             settings.get("signup_bonus", 2), datetime.now().date().isoformat())
        )
        conn.commit()
    conn.close()

def get_user(uid):
    conn = db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE uid=?", (str(uid),))
    r = c.fetchone()
    conn.close()
    return dict(r) if r else {}

def is_admin(uid):
    if uid == OWNER_ID:
        return True
    return bool(get_user(uid).get("is_admin"))

def is_blocked(uid):
    conn = db()
    c = conn.cursor()
    c.execute("SELECT 1 FROM blocked WHERE uid=?", (str(uid),))
    r = c.fetchone()
    conn.close()
    return bool(r)

def is_subscribed(uid):
    u = get_user(uid)
    exp = u.get("sub_expires")
    if not exp:
        return False
    try:
        return datetime.fromisoformat(exp) > datetime.now()
    except Exception:
        return False

def get_email_day_count(email):
    day = datetime.now().date().isoformat()
    conn = db()
    c = conn.cursor()
    c.execute("SELECT count FROM daily_email_usage WHERE email=? AND day=?", (email, day))
    r = c.fetchone()
    conn.close()
    return r["count"] if r else 0

def bump_email_day_count(email):
    day = datetime.now().date().isoformat()
    conn = db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO daily_email_usage (email,day,count) VALUES (?,?,1) "
        "ON CONFLICT(email,day) DO UPDATE SET count=count+1",
        (email, day)
    )
    conn.commit()
    conn.close()

def get_repeat_count(uid, email):
    conn = db()
    c = conn.cursor()
    c.execute("SELECT count FROM repeat_counts WHERE uid=? AND email=?", (str(uid), email))
    r = c.fetchone()
    conn.close()
    return r["count"] if r else 0

def bump_repeat_count(uid, email):
    conn = db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO repeat_counts (uid,email,count) VALUES (?,?,1) "
        "ON CONFLICT(uid,email) DO UPDATE SET count=count+1",
        (str(uid), email)
    )
    conn.commit()
    conn.close()

def update_health(email, ok):
    conn = db()
    c = conn.cursor()
    now = datetime.now().isoformat()
    if ok:
        c.execute(
            "INSERT INTO email_health (email,ok_count,last_ok) VALUES (?,1,?) "
            "ON CONFLICT(email) DO UPDATE SET ok_count=ok_count+1, last_ok=?",
            (email, now, now)
        )
    else:
        c.execute(
            "INSERT INTO email_health (email,fail_count,last_fail) VALUES (?,1,?) "
            "ON CONFLICT(email) DO UPDATE SET fail_count=fail_count+1, last_fail=?",
            (email, now, now)
        )
    conn.commit()
    conn.close()

def log_sent(uid, service, to_email, from_email, subject, status):
    conn = db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO sent_emails (uid,service,to_email,from_email,subject,status,sent_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (str(uid), service, to_email, from_email, subject, status, datetime.now().isoformat())
    )
    conn.commit()
    conn.close()

def log_audit(admin_uid, action, target="", details=""):
    conn = db()
    c = conn.cursor()
    c.execute(
        "INSERT INTO audit_log (admin_uid,action,target,details,created_at) VALUES (?,?,?,?,?)",
        (str(admin_uid), action, target, details, datetime.now().isoformat())
    )
    conn.commit()
    conn.close()

def load_redeem():
    conn = db()
    c = conn.cursor()
    c.execute("SELECT code, credits, max_uses, uses, used_by FROM redeem_codes")
    out = {}
    for r in c.fetchall():
        try:
            ub = json.loads(r["used_by"]) if r["used_by"] else []
        except Exception:
            ub = []
        out[r["code"]] = {"credits": r["credits"], "max_uses": r["max_uses"],
                          "uses": r["uses"], "used_by": ub}
    conn.close()
    return out

def load_subs():
    conn = db()
    c = conn.cursor()
    c.execute("SELECT * FROM subscriptions")
    d = {r["sid"]: dict(r) for r in c.fetchall()}
    conn.close()
    return d

# ============================================================
# EMAILER
# ============================================================
def _apply_replacements(subject, body, replacements):
    for k, v in replacements.items():
        subject = subject.replace(k, v)
        body = body.replace(k, v)
    return subject, body

def send_bulk(recipients, quantity, uid, service, subject_tpl, body_tpl,
              replacements, attachment_bytes):
    pool = user_email_pool(uid)
    if not pool:
        return {"ok": False, "error": "no_emails"}
    max_rep = int(settings.get("max_repeat_per_email_per_user", 5))
    max_daily = int(settings.get("daily_per_email_limit", 500))
    total = quantity * len(recipients)
    senders = list(pool.items())
    seq = []
    while len(seq) < total:
        progressed = False
        for se, pw in senders:
            if len(seq) >= total:
                break
            if get_repeat_count(uid, se) >= max_rep:
                continue
            if get_email_day_count(se) >= max_daily:
                continue
            seq.append((se, pw))
            bump_repeat_count(uid, se)
            progressed = True
        if not progressed:
            break
    sent = failed = 0
    idx = 0
    for se, pw in seq:
        to_email = recipients[idx % len(recipients)]
        idx += 1
        subject, body = _apply_replacements(subject_tpl, body_tpl, replacements)
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = se
            msg["To"] = to_email
            msg.set_content(body)
            if attachment_bytes:
                msg.add_attachment(attachment_bytes, maintype='image',
                                   subtype='jpeg', filename="screenshot.jpg")
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=SMTP_TIMEOUT) as s:
                s.ehlo()
                s.starttls()
                s.ehlo()
                s.login(se, pw)
                s.send_message(msg)
            sent += 1
            bump_email_day_count(se)
            update_health(se, True)
            log_sent(uid, service, to_email, se, subject, "sent")
        except Exception as e:
            failed += 1
            update_health(se, False)
            log_sent(uid, service, to_email, se, subject, f"fail: {str(e)[:60]}")
    return {"ok": True, "sent": sent, "failed": failed, "requested": total}

def verify_email_smtp(email, pw):
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as s:
            s.ehlo()
            s.starttls()
            s.ehlo()
            s.login(email, pw)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)[:80]}

# ============================================================
# UTILS
# ============================================================
def gen_code(n=8):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=n))

def verify_utr(utr, amount):
    try:
        r = requests.get(PAYMENT_API, params={"utr": utr, "amount": amount}, timeout=20)
        return r.json()
    except Exception as e:
        return {"status": "error", "message": str(e)}

def fmt_date(s):
    if not s:
        return "—"
    return s[:10]

# ============================================================
# KEYBOARDS
# ============================================================
def B(t, d):
    return InlineKeyboardButton(t, callback_data=d)

def main_menu(uid):
    kb = [
        [B("🚫 TG BANNER", "svc_tgban"), B("🔓 TG UNBANNER", "svc_tgunban")],
        [B("📸 Insta Ban", "svc_instaban"), B("🔄 Insta Unban", "svc_instaunban")],
        [B("👻 Snap Ban", "svc_snapban"), B("🔄 Snap Unban", "svc_snapunban")],
        [B("💬 WP Ban", "svc_wpban"), B("🔄 WP Unban", "svc_wpunban")],
        [B("📖 About", "menu_about"), B("👤 Profile", "menu_profile")],
        [B("💳 Buy Subscription", "menu_buy"), B("🎟 Redeem", "menu_redeem")],
        [B("🔗 Referral", "menu_referral"), B("📧 My Emails", "menu_my_emails")],
        [B("ℹ️ Help", "menu_help")],
    ]
    return InlineKeyboardMarkup(kb)

def admin_panel():
    return InlineKeyboardMarkup([
        [B("📧 Global Emails", "adm_emails"), B("📦 Subscriptions", "adm_subs")],
        [B("👥 Users", "adm_users"), B("🎟 Redeem Codes", "adm_redeem")],
        [B("📢 Broadcast", "adm_broadcast"), B("📢 Force Join", "adm_forcejoin")],
        [B("🎥 Videos", "adm_videos"), B("⚙️ Settings", "adm_settings")],
        [B("💾 Export", "adm_export"), B("👮 Admins", "adm_admins")],
        [B("📊 Email Usage", "adm_usage"), B("📜 Audit Log", "adm_audit")],
        [B("⬅️ Back", "main_menu")],
    ])

def recipient_mode_menu(service):
    return InlineKeyboardMarkup([
        [B("📨 Single Email", f"single_{service}"), B("🔄 All Emails (Rotate)", f"all_{service}")],
        [B("✍️ Custom Template", f"custom_{service}")],
        [B("⬅️ Back", "main_menu")],
    ])

def single_email_menu(service):
    emails = get_all_emails(service)
    kb = [[B(f"📧 {em}", f"pick_{service}_{em}")] for em in emails]
    kb.append([B("⬅️ Back", f"svc_{service}")])
    return InlineKeyboardMarkup(kb)

def all_emails_menu(service):
    emails = get_all_emails(service)
    kb = [[B(f"🔄 {em}", f"allpick_{service}_{em}")] for em in emails]
    kb.append([B("⬅️ Back", f"svc_{service}")])
    return InlineKeyboardMarkup(kb)

def cancel_menu():
    return InlineKeyboardMarkup([[B("❌ Cancel", "cancel")]])

def skip_ss_menu():
    return InlineKeyboardMarkup([
        [B("⏭ Skip Screenshot", "skip_ss")],
        [B("❌ Cancel", "cancel")],
    ])

def confirm_menu():
    return InlineKeyboardMarkup([
        [B("✅ Confirm & Send", "confirm_send")],
        [B("❌ Cancel", "cancel")],
    ])

def buy_menu(subs):
    kb = [[B(f"💳 {s['name']} — ₹{s['price']} / {s['days']}d", f"buy_{sid}")]
          for sid, s in subs.items()]
    kb.append([B("⬅️ Back", "main_menu")])
    return InlineKeyboardMarkup(kb)

def buy_qr_menu(sid):
    return InlineKeyboardMarkup([
        [B("✅ I Paid — Send UTR", f"paid_{sid}")],
        [B("⬅️ Back", "menu_buy")],
    ])

def my_emails_menu():
    return InlineKeyboardMarkup([
        [B("➕ Add Email", "my_add_email"), B("🗑 Remove", "my_rem_email")],
        [B("⬅️ Back", "main_menu")],
    ])

def admin_emails_menu():
    return InlineKeyboardMarkup([
        [B("➕ Add", "adm_add_email"), B("📤 Bulk Upload", "adm_bulk_email")],
        [B("🗑 Remove", "adm_rem_email")],
        [B("⬅️ Back", "admin_panel")],
    ])

def admin_users_menu():
    return InlineKeyboardMarkup([
        [B("➕ Add Sub", "adm_add_user_sub"), B("🚫 Block", "adm_block_user")],
        [B("✅ Unblock", "adm_unblock_user"), B("💰 Add Credits", "adm_add_credits")],
        [B("➖ Remove Credits", "adm_rem_credits"), B("👮 Make Admin", "adm_make_admin")],
        [B("❌ Remove Admin", "adm_rem_admin"), B("📧 View Emails", "adm_view_user_emails")],
        [B("⬅️ Back", "admin_panel")],
    ])

def admin_settings_menu():
    return InlineKeyboardMarkup([
        [B("🎁 Signup Bonus", "adm_signup_bonus"), B("🔗 Referral Credits", "adm_ref_credits")],
        [B("🔁 Max Repeats", "adm_max_repeat"), B("📖 Guide Text", "adm_guide_text")],
        [B("📧 Users Can Add", "adm_toggle_user_emails")],
        [B("💰 Gmail Add Credits", "adm_gmail_add_credits")],
        [B("⚡ Daily Limit", "adm_daily_limit")],
        [B("⬅️ Back", "admin_panel")],
    ])

def admin_admins_menu():
    return InlineKeyboardMarkup([
        [B("➕ Make Admin", "adm_make_admin"), B("❌ Remove Admin", "adm_rem_admin")],
        [B("⬅️ Back", "admin_panel")],
    ])

def admin_redeem_menu():
    return InlineKeyboardMarkup([
        [B("➕ Create Code", "adm_create_code"), B("📋 List Codes", "adm_list_codes")],
        [B("🗑 Remove Code", "adm_rem_code")],
        [B("⬅️ Back", "admin_panel")],
    ])

def admin_subs_menu():
    return InlineKeyboardMarkup([
        [B("➕ Add", "adm_add_sub"), B("🗑 Remove", "adm_rem_sub")],
        [B("⬅️ Back", "admin_panel")],
    ])

def admin_videos_menu():
    return InlineKeyboardMarkup([
        [B("➕ Add Video", "adm_add_video"), B("🗑 Remove", "adm_rem_video")],
        [B("⬅️ Back", "admin_panel")],
    ])

def admin_forcejoin_menu():
    return InlineKeyboardMarkup([
        [B("➕ Add Public", "fj_add_public"), B("➕ Add Private", "fj_add_private")],
        [B("🗑 Remove", "fj_remove")],
        [B("⬅️ Back", "admin_panel")],
    ])

# ============================================================
# WORKERS
# ============================================================
async def daily_export_worker(app):
    while True:
        try:
            now = datetime.now()
            target = now.replace(hour=DAILY_EXPORT_HOUR, minute=0, second=0, microsecond=0)
            if now >= target:
                target += timedelta(days=1)
            await asyncio.sleep((target - now).total_seconds())
            conn = db()
            c = conn.cursor()
            c.execute("SELECT * FROM users")
            urows = c.fetchall()
            c.execute("SELECT email, app_password FROM global_emails")
            grows = c.fetchall()
            c.execute("SELECT uid, email, app_password FROM user_emails")
            uerows = c.fetchall()
            conn.close()
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["type", "uid", "username", "credits", "referrals",
                        "sub_expires", "daily_reports", "is_admin", "email", "app_password"])
            for u in urows:
                w.writerow(["user", u["uid"], u["username"], u["credits"],
                            u["referrals"], u["sub_expires"] or "",
                            u["daily_reports"], u["is_admin"], "", ""])
            for g in grows:
                w.writerow(["global_email", "", "", "", "", "", "", "",
                            g["email"], g["app_password"]])
            for ue in uerows:
                w.writerow(["user_email", ue["uid"], "", "", "", "", "", "",
                            ue["email"], ue["app_password"]])
            buf.seek(0)
            f = io.BytesIO(buf.getvalue().encode())
            f.name = f"{BOT_NAME}_{datetime.now().strftime('%Y%m%d')}.csv"
            await app.bot.send_document(
                GC_CHAT_ID, f,
                caption=f"💾 {BOT_NAME} — Daily Export {datetime.now().strftime('%Y-%m-%d')}",
                message_thread_id=GC_THREAD_ID
            )
            print(f"[daily-export] Sent to GC {GC_CHAT_ID}")
        except Exception as e:
            print(f"[daily-export] failed: {e}")
            await asyncio.sleep(60 * 60)

async def keep_alive_worker():
    while True:
        try:
            conn = db()
            c = conn.cursor()
            c.execute("SELECT 1")
            c.fetchone()
            conn.close()
            print(f"[keep-alive] {datetime.now().strftime('%H:%M:%S')} — ok")
        except Exception as e:
            print(f"[keep-alive] failed: {e}")
        await asyncio.sleep(6 * 60 * 60)

# ============================================================
# PENDING
# ============================================================
pending = {}

# ============================================================
# HANDLERS
# ============================================================
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    track_user(update)
    uid = str(update.effective_user.id)
    if is_blocked(uid):
        await update.message.reply_text("🚫 You are blocked.")
        return
    u = get_user(uid)
    caption = (
        f"💀 <b>{BOT_NAME}</b>\n\n"
        f"👤 <b>{u.get('first_name','User')}</b> (@{u.get('username','—')})\n"
        f"🆔 <code>{uid}</code>\n"
        f"💰 Credits: <b>{u.get('credits',0)}</b>\n"
        f"💳 Subscription: {'Active' if is_subscribed(uid) else 'None'} — {fmt_date(u.get('sub_expires'))}\n"
        f"📊 Reports left today: {0 if not is_subscribed(uid) else max(0, max((s.get('reports_limit',0) for s in load_subs().values()), default=0) - u.get('daily_reports',0))}\n"
        f"📧 My emails: {len(load_user_emails(uid))}"
    )
    await update.message.reply_text(caption, parse_mode="HTML", reply_markup=main_menu(uid))

# ---- /admin command ----
async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_admin(uid):
        await update.message.reply_text("🚫 Admin only.")
        return
    await update.message.reply_text(
        "🛠️ <b>Admin Panel</b>",
        parse_mode="HTML",
        reply_markup=admin_panel()
    )

async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data
    uid = q.from_user.id
    if is_blocked(uid):
        await q.edit_message_text("🚫 Blocked.")
        return

    if data == "main_menu":
        await q.edit_message_text("Main menu:", reply_markup=main_menu(uid))
        return
    if data == "cancel":
        pending.pop(uid, None)
        await q.edit_message_text("❌ Cancelled.", reply_markup=main_menu(uid))
        return
    if data == "menu_about":
        await q.edit_message_text(f"📖 <b>About</b>\n\n{settings.get('about_text','')}", parse_mode="HTML", reply_markup=main_menu(uid))
        return
    if data == "menu_help":
        await q.edit_message_text(f"💀 <b>Help</b>\n\nContact: {OWNER_USERNAME}", parse_mode="HTML", reply_markup=main_menu(uid))
        return
    if data == "menu_profile":
        u = get_user(uid)
        await q.edit_message_text(
            f"👤 <b>Profile</b>\n\n🆔 <code>{uid}</code>\n💰 Credits: {u.get('credits',0)}\n"
            f"🔗 Referrals: {u.get('referrals',0)}\n📧 Emails: {len(load_user_emails(uid))}",
            parse_mode="HTML", reply_markup=main_menu(uid))
        return
    if data == "menu_redeem":
        pending[uid] = {"step": "redeem_code"}
        await q.edit_message_text("🎟 Enter code:", reply_markup=cancel_menu())
        return
    if data == "menu_referral":
        link = f"https://t.me/{ctx.bot.username}?start=ref_{uid}"
        await q.edit_message_text(f"🔗 <code>{link}</code>", parse_mode="HTML", reply_markup=main_menu(uid))
        return
    if data == "menu_my_emails":
        ue = load_user_emails(uid)
        text = "📧 <b>My Emails</b>\n\n" + ("\n".join(f"• <code>{e}</code>" for e in ue) if ue else "none")
        text += f"\n\n💰 +{settings.get('gmail_add_credits',5)} credits per email"
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=my_emails_menu())
        return
    if data == "my_add_email":
        pending[uid] = {"step": "my_add_email_email"}
        await q.edit_message_text("➕ Enter Gmail:", reply_markup=cancel_menu())
        return
    if data == "my_rem_email":
        ue = load_user_emails(uid)
        if not ue:
            await q.edit_message_text("📧 No emails.", reply_markup=my_emails_menu())
            return
        kb = [[B(f"🗑 {e}", f"my_rmemail_{e}")] for e in ue] + [[B("⬅️ Back", "menu_my_emails")]]
        await q.edit_message_text("Select:", reply_markup=InlineKeyboardMarkup(kb))
        return
    if data.startswith("my_rmemail_"):
        conn = db()
        c = conn.cursor()
        c.execute("DELETE FROM user_emails WHERE uid=? AND email=?", (str(uid), data[11:]))
        conn.commit()
        conn.close()
        await q.edit_message_text("✅ Removed.", reply_markup=my_emails_menu())
        return
    if data.startswith("my_confirm_email_"):
        info = pending.pop(f"my_confirm_{data[18:]}", None)
        if not info:
            await q.edit_message_text("❌ Expired.", reply_markup=my_emails_menu())
            return
        email, pw = info["email"], info["pw"]
        await q.edit_message_text("🔐 Verifying...")
        res = verify_email_smtp(email, pw)
        if not res["ok"]:
            await q.edit_message_text(f"❌ Failed: {res.get('error','?')[:60]}", reply_markup=my_emails_menu())
            return
        conn = db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO user_emails (uid,email,app_password,added_at) VALUES (?,?,?,?) "
            "ON CONFLICT(uid,email) DO UPDATE SET app_password=?",
            (str(uid), email, pw, datetime.now().isoformat(), pw))
        bonus = settings.get("gmail_add_credits", 5)
        c.execute("UPDATE users SET credits = credits + ?, gmail_credits_claimed = gmail_credits_claimed + ? WHERE uid=?",
                  (bonus, bonus, str(uid)))
        conn.commit()
        conn.close()
        await q.edit_message_text(f"✅ Added <code>{email}</code>\n\n💰 +{bonus} credits!",
                                  parse_mode="HTML", reply_markup=my_emails_menu())
        return

    if data == "menu_buy":
        subs = load_subs()
        if not subs:
            await q.edit_message_text("💳 No plans.", reply_markup=main_menu(uid))
            return
        await q.edit_message_text("💳 <b>Buy Subscription</b>", parse_mode="HTML", reply_markup=buy_menu(subs))
        return
    if data.startswith("buy_"):
        sid = data[4:]
        s = load_subs().get(sid)
        if not s:
            await q.edit_message_text("❌ Plan gone.", reply_markup=main_menu(uid))
            return
        await q.edit_message_text(
            f"💳 <b>{s['name']}</b>\n\n💰 ₹{s['price']} · 📅 {s['days']}d · 📊 {s['reports_limit']}/day\n\n"
            f"QR: <a href='{s['qr']}'>View</a>",
            parse_mode="HTML", reply_markup=buy_qr_menu(sid))
        return
    if data.startswith("paid_"):
        pending[uid] = {"step": "utr", "sid": data[4:]}
        await q.edit_message_text("📝 Send UTR:", reply_markup=cancel_menu())
        return

    if data.startswith("svc_"):
        service = data[4:]
        await q.edit_message_text(
            f"<b>{SERVICES[service]['label']}</b>\n\nChoose mode:",
            parse_mode="HTML", reply_markup=recipient_mode_menu(service))
        return
    if data.startswith("single_"):
        service = data[7:]
        await q.edit_message_text("Choose recipient:", reply_markup=single_email_menu(service))
        return
    if data.startswith("all_"):
        service = data[4:]
        await q.edit_message_text("All emails (rotate):", reply_markup=all_emails_menu(service))
        return
    if data.startswith("pick_"):
        parts = data.split("_", 2)
        service, em = parts[1], parts[2]
        t = get_template(service, em)
        if not t:
            await q.edit_message_text("❌ Template not found.", reply_markup=main_menu(uid))
            return
        pending[uid] = {"step": "info", "service": service, "recipients": [em], "tmpl": t}
        await q.edit_message_text(
            f"📧 <b>{em}</b>\n\nTemplate: <b>{t['name']}</b>\n\nSend:\n<code>username | reason | description</code>",
            parse_mode="HTML", reply_markup=cancel_menu())
        return
    if data.startswith("allpick_"):
        parts = data.split("_", 2)
        service, em = parts[1], parts[2]
        t = get_template(service, em)
        pending[uid] = {"step": "info", "service": service,
                        "recipients": get_all_emails(service), "tmpl": t}
        await q.edit_message_text(
            f"🔄 <b>All emails (rotate)</b>\n\nService: {SERVICES[service]['label']}\n\n"
            f"Send:\n<code>username | reason | description</code>",
            parse_mode="HTML", reply_markup=cancel_menu())
        return
    if data.startswith("custom_"):
        service = data[7:]
        pending[uid] = {"step": "custom_subject", "service": service,
                        "recipients": get_all_emails(service)}
        await q.edit_message_text(
            f"✍️ <b>Custom Template</b>\n\nService: {SERVICES[service]['label']}\n\nSubject:",
            parse_mode="HTML", reply_markup=cancel_menu())
        return

    if data == "skip_ss":
        st = pending.get(uid, {})
        st["screenshot"] = None
        st["step"] = "quantity"
        pending[uid] = st
        await q.edit_message_text("📊 <b>Quantity</b>", parse_mode="HTML", reply_markup=cancel_menu())
        return

    if data == "confirm_send":
        st = pending.get(uid, {})
        if st.get("step") != "confirm":
            await q.edit_message_text("❌ Nothing.", reply_markup=main_menu(uid))
            return
        pending.pop(uid, None)
        msg = await q.edit_message_text("📧 Sending...")
        r = send_bulk(
            st["recipients"], st.get("quantity", 1), uid, st["service"],
            st["tmpl"]["subject"], st["tmpl"]["body"],
            st.get("replacements", {}), st.get("screenshot"))
        if r.get("ok"):
            await msg.edit_text(
                f"✅ <b>Sent</b>\n\n📧 Recipients: {len(st['recipients'])}\n"
                f"📊 Qty each: {st.get('quantity',1)}\n"
                f"✅ Sent: {r.get('sent',0)}\n❌ Failed: {r.get('failed',0)}",
                parse_mode="HTML", reply_markup=main_menu(uid))
        else:
            await msg.edit_text(f"❌ {r.get('error','failed')}", reply_markup=main_menu(uid))
        return

    # ---- ADMIN (via /admin command button) ----
    if data == "admin_panel":
        if not is_admin(uid):
            await q.edit_message_text("🚫 Admin only.", reply_markup=main_menu(uid))
            return
        await q.edit_message_text("🛠️ <b>Admin Panel</b>", parse_mode="HTML", reply_markup=admin_panel())
        return

    if data == "adm_emails":
        conn = db()
        c = conn.cursor()
        c.execute("SELECT email, enabled FROM global_emails")
        rows = c.fetchall()
        conn.close()
        text = "📧 <b>Global Emails</b>\n\n" + (
            "\n".join(f"{'✅' if r['enabled'] else '❌'} <code>{r['email']}</code>" for r in rows)
            if rows else "none")
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=admin_emails_menu())
        return
    if data == "adm_add_email":
        pending[uid] = {"step": "add_email_email"}
        await q.edit_message_text("➕ Enter Gmail:", reply_markup=cancel_menu())
        return
    if data == "adm_bulk_email":
        pending[uid] = {"step": "bulk_email"}
        await q.edit_message_text("📤 Bulk upload:\n<code>email,password</code> per line", parse_mode="HTML", reply_markup=cancel_menu())
        return
    if data == "adm_rem_email":
        conn = db()
        c = conn.cursor()
        c.execute("SELECT email FROM global_emails")
        rows = c.fetchall()
        conn.close()
        kb = [[B(f"🗑 {r['email']}", f"rmemail_{r['email']}")] for r in rows] + [[B("⬅️ Back", "adm_emails")]]
        await q.edit_message_text("Select:", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
        return
    if data.startswith("rmemail_"):
        conn = db()
        c = conn.cursor()
        c.execute("DELETE FROM global_emails WHERE email=?", (data[8:],))
        conn.commit()
        conn.close()
        await q.edit_message_text("✅ Removed.", reply_markup=admin_emails_menu())
        return
    if data.startswith("confirm_email_"):
        info = pending.pop(f"confirm_{data[14:]}", None)
        if not info:
            await q.edit_message_text("❌ Expired.", reply_markup=admin_emails_menu())
            return
        email, pw = info["email"], info["pw"]
        await q.edit_message_text("🔐 Verifying...")
        res = verify_email_smtp(email, pw)
        if not res["ok"]:
            await q.edit_message_text(f"❌ Failed: {res.get('error','?')[:60]}", reply_markup=admin_emails_menu())
            return
        conn = db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO global_emails (email,app_password,added_at,enabled) VALUES (?,?,?,1) "
            "ON CONFLICT(email) DO UPDATE SET app_password=?",
            (email, pw, datetime.now().isoformat(), pw))
        conn.commit()
        conn.close()
        log_audit(uid, "add_email", email)
        await q.edit_message_text(f"✅ Added {email}", reply_markup=admin_emails_menu())
        return

    if data == "adm_subs":
        subs = load_subs()
        text = "📦 <b>Plans</b>\n\n" + (
            "\n".join(f"• {s['name']} — ₹{s['price']}/{s['days']}d" for s in subs.values())
            if subs else "none")
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=admin_subs_menu())
        return
    if data == "adm_add_sub":
        pending[uid] = {"step": "add_sub_name"}
        await q.edit_message_text("➕ Name:", reply_markup=cancel_menu())
        return
    if data == "adm_rem_sub":
        subs = load_subs()
        kb = [[B(f"🗑 {s['name']}", f"rmsub_{sid}")] for sid, s in subs.items()] + [[B("⬅️ Back", "adm_subs")]]
        await q.edit_message_text("Select:", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
        return
    if data.startswith("rmsub_"):
        conn = db()
        c = conn.cursor()
        c.execute("DELETE FROM subscriptions WHERE sid=?", (data[6:],))
        conn.commit()
        conn.close()
        await q.edit_message_text("✅ Removed.", reply_markup=admin_subs_menu())
        return

    if data == "adm_users":
        conn = db()
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM users")
        uc = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM blocked")
        bc = c.fetchone()[0]
        conn.close()
        await q.edit_message_text(f"👥 Users: {uc}\n🚫 Blocked: {bc}", reply_markup=admin_users_menu())
        return
    if data == "adm_block_user":
        pending[uid] = {"step": "block_user"}
        await q.edit_message_text("🚫 Chat ID:", reply_markup=cancel_menu())
        return
    if data == "adm_unblock_user":
        pending[uid] = {"step": "unblock_user"}
        await q.edit_message_text("✅ Chat ID:", reply_markup=cancel_menu())
        return
    if data == "adm_add_credits":
        pending[uid] = {"step": "add_credits"}
        await q.edit_message_text("💰 <code>chat_id | amount</code>", parse_mode="HTML", reply_markup=cancel_menu())
        return
    if data == "adm_rem_credits":
        pending[uid] = {"step": "rem_credits"}
        await q.edit_message_text("➖ <code>chat_id | amount</code>", parse_mode="HTML", reply_markup=cancel_menu())
        return
    if data == "adm_make_admin":
        pending[uid] = {"step": "make_admin"}
        await q.edit_message_text("👮 Chat ID:", reply_markup=cancel_menu())
        return
    if data == "adm_rem_admin":
        pending[uid] = {"step": "rem_admin"}
        await q.edit_message_text("❌ Chat ID:", reply_markup=cancel_menu())
        return
    if data == "adm_view_user_emails":
        conn = db()
        c = conn.cursor()
        c.execute("SELECT uid, email FROM user_emails")
        rows = c.fetchall()
        conn.close()
        text = "📧 <b>User Emails</b>\n\n"
        by_uid = {}
        for r in rows:
            by_uid.setdefault(r["uid"], []).append(r["email"])
        for u_, emails in by_uid.items():
            text += f"👤 <code>{u_}</code>: {len(emails)}\n"
            for e in emails:
                text += f"   • {e}\n"
        await q.edit_message_text(text[:4000], parse_mode="HTML", reply_markup=admin_users_menu())
        return

    if data == "adm_settings":
        await q.edit_message_text(
            f"⚙️ <b>Settings</b>\n\n🎁 Bonus: {settings.get('signup_bonus',2)}\n"
            f"🔗 Ref: {settings.get('referral_credits',4)}\n"
            f"💰 Gmail add: {settings.get('gmail_add_credits',5)}\n"
            f"⚡ Daily limit: {settings.get('daily_per_email_limit',500)}",
            parse_mode="HTML", reply_markup=admin_settings_menu())
        return
    if data == "adm_signup_bonus":
        pending[uid] = {"step": "signup_bonus"}
        await q.edit_message_text("🎁 Credits:", reply_markup=cancel_menu())
        return
    if data == "adm_ref_credits":
        pending[uid] = {"step": "ref_credits"}
        await q.edit_message_text("🔗 Credits:", reply_markup=cancel_menu())
        return
    if data == "adm_gmail_add_credits":
        pending[uid] = {"step": "gmail_add_credits"}
        await q.edit_message_text("💰 Credits:", reply_markup=cancel_menu())
        return
    if data == "adm_daily_limit":
        pending[uid] = {"step": "daily_limit"}
        await q.edit_message_text("⚡ Daily per-email limit:", reply_markup=cancel_menu())
        return
    if data == "adm_max_repeat":
        pending[uid] = {"step": "max_repeat"}
        await q.edit_message_text("🔁 Max repeats per email per user:", reply_markup=cancel_menu())
        return
    if data == "adm_guide_text":
        pending[uid] = {"step": "guide_text"}
        await q.edit_message_text("📖 Guide:", reply_markup=cancel_menu())
        return
    if data == "adm_toggle_user_emails":
        cur = bool(settings.get("gmail_allowed_for_users", True))
        save_setting("gmail_allowed_for_users", not cur)
        settings["gmail_allowed_for_users"] = not cur
        await q.edit_message_text(f"📧 Users can add: {settings['gmail_allowed_for_users']}", reply_markup=admin_settings_menu())
        return

    if data == "adm_admins":
        conn = db()
        c = conn.cursor()
        c.execute("SELECT uid FROM users WHERE is_admin=1")
        admins = [r["uid"] for r in c.fetchall()]
        conn.close()
        text = "👮 <b>Admins</b>\n\n" + "\n".join(f"• <code>{a}</code>" for a in admins)
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=admin_admins_menu())
        return

    if data == "adm_redeem":
        await q.edit_message_text("🎟 <b>Redeem</b>", parse_mode="HTML", reply_markup=admin_redeem_menu())
        return
    if data == "adm_create_code":
        pending[uid] = {"step": "create_code"}
        await q.edit_message_text("🎟 <code>credits | max_uses</code> or <code>auto</code>", parse_mode="HTML", reply_markup=cancel_menu())
        return
    if data == "adm_list_codes":
        codes = load_redeem()
        if not codes:
            await q.edit_message_text("🎟 None.", reply_markup=admin_redeem_menu())
            return
        text = "🎟 <b>Codes</b>\n\n" + "\n".join(
            f"<code>{c}</code> — {i['credits']} × {i['uses']}/{i['max_uses']}"
            for c, i in codes.items())
        await q.edit_message_text(text[:4000], parse_mode="HTML", reply_markup=admin_redeem_menu())
        return
    if data == "adm_rem_code":
        codes = load_redeem()
        kb = [[B(f"🗑 {c}", f"rmcode_{c}")] for c in codes] + [[B("⬅️ Back", "adm_redeem")]]
        await q.edit_message_text("Select:", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
        return
    if data.startswith("rmcode_"):
        conn = db()
        c = conn.cursor()
        c.execute("DELETE FROM redeem_codes WHERE code=?", (data[7:],))
        conn.commit()
        conn.close()
        await q.edit_message_text("✅ Removed.", reply_markup=admin_redeem_menu())
        return

    if data == "adm_audit":
        conn = db()
        c = conn.cursor()
        c.execute("SELECT admin_uid, action, target, created_at FROM audit_log ORDER BY id DESC LIMIT 20")
        rows = c.fetchall()
        conn.close()
        if not rows:
            await q.edit_message_text("📜 No audit log yet.", reply_markup=admin_panel())
            return
        text = "📜 <b>Audit Log</b>\n\n"
        for r in rows:
            text += f"• {r['created_at'][:16]} — {r['action']} {r['target']}\n"
        await q.edit_message_text(text[:4000], parse_mode="HTML", reply_markup=admin_panel())
        return

    if data == "adm_usage":
        conn = db()
        c = conn.cursor()
        c.execute("SELECT email, count FROM daily_email_usage WHERE day=?", (datetime.now().date().isoformat(),))
        rows = c.fetchall()
        conn.close()
        text = "📊 <b>Today's Email Usage</b>\n\n"
        if not rows:
            text += "none"
        else:
            for r in rows:
                text += f"• {r['email']}: {r['count']}/500\n"
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=admin_panel())
        return

    if data == "adm_broadcast":
        pending[uid] = {"step": "broadcast"}
        await q.edit_message_text("📢 Message:", reply_markup=cancel_menu())
        return

    if data == "adm_export":
        conn = db()
        c = conn.cursor()
        c.execute("SELECT * FROM users")
        urows = c.fetchall()
        c.execute("SELECT email, app_password FROM global_emails")
        grows = c.fetchall()
        c.execute("SELECT uid, email, app_password FROM user_emails")
        uerows = c.fetchall()
        conn.close()
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["type", "uid", "username", "credits", "referrals",
                    "sub_expires", "daily_reports", "is_admin", "email", "app_password"])
        for u in urows:
            w.writerow(["user", u["uid"], u["username"], u["credits"],
                        u["referrals"], u["sub_expires"] or "",
                        u["daily_reports"], u["is_admin"], "", ""])
        for g in grows:
            w.writerow(["global_email", "", "", "", "", "", "", "", g["email"], g["app_password"]])
        for ue in uerows:
            w.writerow(["user_email", ue["uid"], "", "", "", "", "", "", ue["email"], ue["app_password"]])
        buf.seek(0)
        f = io.BytesIO(buf.getvalue().encode())
        f.name = f"{BOT_NAME}_{datetime.now().strftime('%Y%m%d_%H%M')}.csv"
        await q.message.reply_document(f, caption="💾 Export")
        await q.edit_message_text("✅ Exported.", reply_markup=admin_panel())
        return

    if data == "adm_videos":
        await q.edit_message_text("🎥 <b>Videos</b>", parse_mode="HTML", reply_markup=admin_videos_menu())
        return
    if data == "adm_add_video":
        pending[uid] = {"step": "add_video_title"}
        await q.edit_message_text("🎥 Title:", reply_markup=cancel_menu())
        return
    if data == "adm_rem_video":
        vids = settings.get("guide_videos", [])
        if not vids:
            await q.edit_message_text("🎥 None.", reply_markup=admin_panel())
            return
        kb = [[B(f"🗑 {v.get('title','?')}", f"rmvid_{i}")] for i, v in enumerate(vids)] + [[B("⬅️ Back", "adm_videos")]]
        await q.edit_message_text("Select:", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
        return
    if data.startswith("rmvid_"):
        idx = int(data[6:])
        vids = settings.get("guide_videos", [])
        if 0 <= idx < len(vids):
            vids.pop(idx)
        save_setting("guide_videos", vids)
        settings["guide_videos"] = vids
        await q.edit_message_text("✅ Removed.", reply_markup=admin_panel())
        return

    if data == "adm_forcejoin":
        entries = settings.get("force_join_channels", [])
        text = "📢 <b>Force Join</b>\n\n"
        if not entries:
            text += "none"
        else:
            for ch in entries:
                icon = "🔒" if ch.get("type") == "private" else "🌐"
                text += f"{icon} {ch.get('username','?')}\n"
        await q.edit_message_text(text, parse_mode="HTML", reply_markup=admin_forcejoin_menu())
        return
    if data == "fj_add_public":
        pending[uid] = {"step": "fj_add_public_username"}
        await q.edit_message_text("➕ Username:", reply_markup=cancel_menu())
        return
    if data == "fj_add_private":
        pending[uid] = {"step": "fj_add_private_username"}
        await q.edit_message_text("➕ Username:", reply_markup=cancel_menu())
        return
    if data == "fj_remove":
        entries = settings.get("force_join_channels", [])
        if not entries:
            await q.edit_message_text("None.", reply_markup=admin_panel())
            return
        kb = [[B(f"🗑 {c.get('username','?')}", f"fj_rm_{i}")] for i, c in enumerate(entries)]
        kb.append([B("⬅️ Back", "adm_forcejoin")])
        await q.edit_message_text("Select:", parse_mode="HTML", reply_markup=InlineKeyboardMarkup(kb))
        return
    if data.startswith("fj_rm_"):
        idx = int(data[6:])
        entries = settings.get("force_join_channels", [])
        if 0 <= idx < len(entries):
            removed = entries.pop(idx)
            save_setting("force_join_channels", entries)
            settings["force_join_channels"] = entries
            await q.edit_message_text(f"✅ Removed {removed.get('username','?')}", reply_markup=admin_forcejoin_menu())
        return

async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    track_user(update)
    if is_blocked(uid):
        return
    st = pending.get(uid)
    text = (update.message.text or "").strip()
    if not st:
        await update.message.reply_text("Use /start.", reply_markup=main_menu(uid))
        return

    if st["step"] == "info":
        p = [x.strip() for x in text.split("|")]
        if len(p) < 2:
            await update.message.reply_text("❌ username | reason | description")
            return
        uname = p[0].lstrip("@")
        st["replacements"] = {
            "[username]": uname,
            "[description]": p[-1],
            "[reason]": p[1] if len(p) > 2 else "",
            "[link]": f"t.me/{uname}",
            "[date]": datetime.now().strftime("%Y-%m-%d"),
        }
        st["step"] = "screenshot_prompt"
        pending[uid] = st
        await update.message.reply_text("📸 Screenshot (optional):", reply_markup=skip_ss_menu())
        return

    if st["step"] == "custom_subject":
        st["custom_subject"] = text
        st["step"] = "custom_body"
        await update.message.reply_text("✍️ Body:", reply_markup=cancel_menu())
        return
    if st["step"] == "custom_body":
        st["tmpl"] = {"name": "Custom", "subject": st.get("custom_subject", ""), "body": text}
        st["step"] = "info"
        pending[uid] = st
        await update.message.reply_text("🎯 username | reason | description:", reply_markup=cancel_menu())
        return

    if st["step"] == "quantity":
        try:
            q_ = int(text)
        except ValueError:
            await update.message.reply_text("❌ Number.")
            return
        if q_ < 1:
            await update.message.reply_text("❌ 1+")
            return
        st["quantity"] = q_
        st["step"] = "confirm"
        pending[uid] = st
        await update.message.reply_text(
            f"📧 Confirm?\nRecipients: {len(st['recipients'])}\nQty each: {q_}",
            reply_markup=confirm_menu())
        return

    if st["step"] == "utr":
        utr = text.strip()
        sid = st["sid"]
        s = load_subs().get(sid)
        pending.pop(uid, None)
        if not s:
            await update.message.reply_text("❌ Plan gone.")
            return
        conn = db()
        c = conn.cursor()
        c.execute("SELECT 1 FROM used_utrs WHERE utr=?", (utr,))
        if c.fetchone():
            conn.close()
            await update.message.reply_text("❌ UTR already used.", reply_markup=main_menu(uid))
            return
        conn.close()
        msg = await update.message.reply_text("🔍 Verifying...")
        res = verify_utr(utr, s["price"])
        if res.get("status") == "success":
            conn = db()
            c = conn.cursor()
            c.execute("INSERT INTO used_utrs (utr,uid,sid,amount,used_at) VALUES (?,?,?,?,?)",
                      (utr, str(uid), sid, res.get("amount", 0), datetime.now().isoformat()))
            c.execute("UPDATE users SET sub_expires=? WHERE uid=?",
                      ((datetime.now() + timedelta(days=s["days"])).isoformat(), str(uid)))
            conn.commit()
            conn.close()
            await msg.edit_text(f"✅ Verified! ₹{res.get('amount')} · {s['days']}d", reply_markup=main_menu(uid))
        else:
            await msg.edit_text(f"❌ {res.get('message','Failed')}", reply_markup=main_menu(uid))
        return

    if st["step"] == "redeem_code":
        code = text.strip().upper()
        pending.pop(uid, None)
        conn = db()
        c = conn.cursor()
        c.execute("SELECT * FROM redeem_codes WHERE code=?", (code,))
        rc = c.fetchone()
        if not rc:
            conn.close()
            await update.message.reply_text("❌ Invalid.", reply_markup=main_menu(uid))
            return
        if rc["uses"] >= rc["max_uses"]:
            conn.close()
            await update.message.reply_text("❌ Exhausted.", reply_markup=main_menu(uid))
            return
        used_by = json.loads(rc["used_by"] or "[]")
        if str(uid) in used_by:
            conn.close()
            await update.message.reply_text("❌ Already used.", reply_markup=main_menu(uid))
            return
        used_by.append(str(uid))
        c.execute("UPDATE redeem_codes SET uses=uses+1, used_by=? WHERE code=?", (json.dumps(used_by), code))
        c.execute("UPDATE users SET credits = credits + ? WHERE uid=?", (rc["credits"], str(uid)))
        conn.commit()
        conn.close()
        await update.message.reply_text(f"✅ +{rc['credits']} credits!", reply_markup=main_menu(uid))
        return

    if st["step"] == "my_add_email_email":
        if "@" not in text:
            await update.message.reply_text("❌ Invalid.")
            return
        st["email"] = text
        st["step"] = "my_add_email_pw"
        await update.message.reply_text("🔑 Password (16):", reply_markup=cancel_menu())
        return
    if st["step"] == "my_add_email_pw":
        pw = text.replace(" ", "")
        if len(pw) != 16:
            await update.message.reply_text("❌ 16 chars.")
            return
        email = st["email"]
        pending.pop(uid, None)
        token = str(int(time.time()))
        pending[f"my_confirm_{token}"] = {"email": email, "pw": pw}
        await update.message.reply_text(
            f"Confirm: {email}",
            reply_markup=InlineKeyboardMarkup([
                [B("✅ Confirm & Verify", f"my_confirm_email_{token}"), B("❌ Cancel", "menu_my_emails")]
            ]))
        return

    if st["step"] == "add_email_email":
        if "@" not in text:
            await update.message.reply_text("❌ Invalid.")
            return
        st["email"] = text
        st["step"] = "add_email_pw"
        await update.message.reply_text("🔑 Password (16):", reply_markup=cancel_menu())
        return
    if st["step"] == "add_email_pw":
        pw = text.replace(" ", "")
        if len(pw) != 16:
            await update.message.reply_text("❌ 16.")
            return
        email = st["email"]
        pending.pop(uid, None)
        token = str(int(time.time()))
        pending[f"confirm_{token}"] = {"email": email, "pw": pw}
        await update.message.reply_text(
            f"Confirm: {email}",
            reply_markup=InlineKeyboardMarkup([
                [B("✅ Confirm & Verify", f"confirm_email_{token}"), B("❌ Cancel", "adm_emails")]
            ]))
        return

    if st["step"] == "bulk_email":
        pending.pop(uid, None)
        conn = db()
        c = conn.cursor()
        added = 0
        for line in text.splitlines():
            if "," in line:
                e, p = [x.strip() for x in line.split(",", 1)]
                if "@" in e and len(p) == 16:
                    c.execute(
                        "INSERT INTO global_emails (email,app_password,added_at,enabled) VALUES (?,?,?,1) "
                        "ON CONFLICT(email) DO UPDATE SET app_password=?",
                        (e, p, datetime.now().isoformat(), p))
                    added += 1
        conn.commit()
        conn.close()
        await update.message.reply_text(f"✅ Added {added}.", reply_markup=admin_emails_menu())
        return

    if st["step"] == "add_sub_name":
        st["name"] = text
        st["step"] = "add_sub_price"
        await update.message.reply_text("💰 Price:")
        return
    if st["step"] == "add_sub_price":
        try:
            st["price"] = int(text)
        except ValueError:
            await update.message.reply_text("❌ Number.")
            return
        st["step"] = "add_sub_days"
        await update.message.reply_text("📅 Days:")
        return
    if st["step"] == "add_sub_days":
        try:
            st["days"] = int(text)
        except ValueError:
            await update.message.reply_text("❌ Number.")
            return
        st["step"] = "add_sub_limit"
        await update.message.reply_text("📊 Reports limit/day:")
        return
    if st["step"] == "add_sub_limit":
        try:
            st["reports_limit"] = int(text)
        except ValueError:
            await update.message.reply_text("❌ Number.")
            return
        st["step"] = "add_sub_qr"
        await update.message.reply_text("🖼 QR URL:")
        return
    if st["step"] == "add_sub_qr":
        st["qr"] = text
        pending.pop(uid, None)
        sid = str(int(time.time()))
        conn = db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO subscriptions (sid,name,price,days,reports_limit,qr) VALUES (?,?,?,?,?,?)",
            (sid, st["name"], st["price"], st["days"], st["reports_limit"], st["qr"]))
        conn.commit()
        conn.close()
        await update.message.reply_text(f"✅ Plan added: {st['name']}", reply_markup=admin_subs_menu())
        return

    if st["step"] == "add_video_title":
        st["title"] = text
        st["step"] = "add_video_url"
        await update.message.reply_text("🎥 URL:")
        return
    if st["step"] == "add_video_url":
        title = st["title"]
        pending.pop(uid, None)
        vids = settings.get("guide_videos", [])
        vids.append({"title": title, "url": text})
        save_setting("guide_videos", vids)
        settings["guide_videos"] = vids
        await update.message.reply_text(f"✅ Added: {title}", reply_markup=admin_panel())
        return

    if st["step"] == "fj_add_public_username":
        username = text.strip()
        if not username.startswith("@"):
            username = "@" + username
        entries = settings.get("force_join_channels", [])
        entries.append({"type": "public", "username": username,
                        "link": f"https://t.me/{username.lstrip('@')}"})
        save_setting("force_join_channels", entries)
        settings["force_join_channels"] = entries
        pending.pop(uid, None)
        await update.message.reply_text(f"✅ Public: {username}", reply_markup=admin_forcejoin_menu())
        return
    if st["step"] == "fj_add_private_username":
        username = text.strip()
        if not username.startswith("@"):
            username = "@" + username
        st["fj_username"] = username
        st["step"] = "fj_add_private_link"
        await update.message.reply_text("🔗 Invite link:", reply_markup=cancel_menu())
        return
    if st["step"] == "fj_add_private_link":
        link = text.strip()
        if not link.startswith("http"):
            link = "https://" + link
        username = st["fj_username"]
        entries = settings.get("force_join_channels", [])
        entries.append({"type": "private", "username": username, "link": link})
        save_setting("force_join_channels", entries)
        settings["force_join_channels"] = entries
        pending.pop(uid, None)
        await update.message.reply_text(f"✅ Private: {username}", reply_markup=admin_forcejoin_menu())
        return

    if st["step"] == "block_user":
        pending.pop(uid, None)
        conn = db()
        c = conn.cursor()
        c.execute("INSERT OR IGNORE INTO blocked (uid) VALUES (?)", (text.strip(),))
        conn.commit()
        conn.close()
        log_audit(uid, "block", text.strip())
        await update.message.reply_text("🚫 Blocked.", reply_markup=admin_users_menu())
        return
    if st["step"] == "unblock_user":
        pending.pop(uid, None)
        conn = db()
        c = conn.cursor()
        c.execute("DELETE FROM blocked WHERE uid=?", (text.strip(),))
        conn.commit()
        conn.close()
        log_audit(uid, "unblock", text.strip())
        await update.message.reply_text("✅ Unblocked.", reply_markup=admin_users_menu())
        return
    if st["step"] == "add_credits":
        p = [x.strip() for x in text.split("|")]
        if len(p) != 2:
            await update.message.reply_text("❌ chat_id | amount")
            return
        pending.pop(uid, None)
        cid, amt = p[0], int(p[1])
        conn = db()
        c = conn.cursor()
        c.execute("UPDATE users SET credits = credits + ? WHERE uid=?", (amt, cid))
        conn.commit()
        conn.close()
        log_audit(uid, "add_credits", cid, str(amt))
        await update.message.reply_text(f"✅ +{amt} to {cid}", reply_markup=admin_users_menu())
        return
    if st["step"] == "rem_credits":
        p = [x.strip() for x in text.split("|")]
        if len(p) != 2:
            await update.message.reply_text("❌ chat_id | amount")
            return
        pending.pop(uid, None)
        cid, amt = p[0], int(p[1])
        conn = db()
        c = conn.cursor()
        c.execute("UPDATE users SET credits = MAX(0, credits - ?) WHERE uid=?", (amt, cid))
        conn.commit()
        conn.close()
        log_audit(uid, "rem_credits", cid, str(amt))
        await update.message.reply_text(f"✅ -{amt} to {cid}", reply_markup=admin_users_menu())
        return
    if st["step"] == "make_admin":
        pending.pop(uid, None)
        conn = db()
        c = conn.cursor()
        c.execute("UPDATE users SET is_admin=1 WHERE uid=?", (text.strip(),))
        conn.commit()
        conn.close()
        log_audit(uid, "make_admin", text.strip())
        await update.message.reply_text(f"✅ {text} admin.", reply_markup=admin_admins_menu())
        return
    if st["step"] == "rem_admin":
        pending.pop(uid, None)
        conn = db()
        c = conn.cursor()
        c.execute("UPDATE users SET is_admin=0 WHERE uid=?", (text.strip(),))
        conn.commit()
        conn.close()
        log_audit(uid, "rem_admin", text.strip())
        await update.message.reply_text(f"✅ {text} removed.", reply_markup=admin_admins_menu())
        return

    if st["step"] == "add_user_sub_chat":
        st["chat_id"] = text
        st["step"] = "add_user_sub_days"
        await update.message.reply_text("📅 Days:")
        return
    if st["step"] == "add_user_sub_days":
        try:
            days = int(text)
        except ValueError:
            await update.message.reply_text("❌ Number.")
            return
        cid = st["chat_id"]
        pending.pop(uid, None)
        conn = db()
        c = conn.cursor()
        c.execute("UPDATE users SET sub_expires=? WHERE uid=?",
                  ((datetime.now() + timedelta(days=days)).isoformat(), cid))
        conn.commit()
        conn.close()
        log_audit(uid, "add_user_sub", cid, str(days))
        await update.message.reply_text("✅ Added.", reply_markup=admin_users_menu())
        try:
            await ctx.bot.send_message(int(cid), f"✅ Subscription {days}d activated!")
        except Exception:
            pass
        return

    if st["step"] == "broadcast":
        pending.pop(uid, None)
        conn = db()
        c = conn.cursor()
        c.execute("SELECT uid FROM users")
        rows = c.fetchall()
        conn.close()
        sent = 0
        for u in rows:
            try:
                await ctx.bot.send_message(int(u["uid"]), text)
                sent += 1
            except Exception:
                pass
        log_audit(uid, "broadcast", "all", f"sent={sent}")
        await update.message.reply_text(f"📢 Sent {sent}/{len(rows)}.")
        return

    if st["step"] in ("signup_bonus", "ref_credits", "max_repeat",
                      "gmail_add_credits", "daily_limit"):
        pending.pop(uid, None)
        try:
            v = int(text)
        except ValueError:
            return
        mapping = {
            "signup_bonus": "signup_bonus",
            "ref_credits": "referral_credits",
            "max_repeat": "max_repeat_per_email_per_user",
            "gmail_add_credits": "gmail_add_credits",
            "daily_limit": "daily_per_email_limit",
        }
        key = mapping[st["step"]]
        save_setting(key, v)
        settings[key] = v
        await update.message.reply_text(f"✅ {key} = {v}", reply_markup=admin_settings_menu())
        return

    if st["step"] == "guide_text":
        pending.pop(uid, None)
        save_setting("guide_text", text)
        settings["guide_text"] = text
        await update.message.reply_text("✅ Set.", reply_markup=admin_panel())
        return

    if st["step"] == "create_code":
        pending.pop(uid, None)
        if text.lower() == "auto":
            code, credits, max_uses = gen_code(8), 10, 1
        else:
            p = [x.strip() for x in text.split("|")]
            if len(p) != 2:
                await update.message.reply_text("❌ credits | max_uses")
                return
            code, credits, max_uses = gen_code(8), int(p[0]), int(p[1])
        conn = db()
        c = conn.cursor()
        c.execute(
            "INSERT INTO redeem_codes (code,credits,max_uses,uses,used_by) VALUES (?,?,?,?,?)",
            (code, credits, max_uses, 0, "[]"))
        conn.commit()
        conn.close()
        log_audit(uid, "create_code", code)
        await update.message.reply_text(
            f"✅ <code>{code}</code> — {credits} × {max_uses}",
            parse_mode="HTML", reply_markup=admin_redeem_menu())
        return

    await update.message.reply_text("Use /start.", reply_markup=main_menu(uid))

async def on_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    st = pending.get(uid)
    if not st or st.get("step") != "screenshot_prompt":
        return
    photo = update.message.photo[-1]
    file = await ctx.bot.get_file(photo.file_id)
    fb = await file.download_as_bytearray()
    st["screenshot"] = bytes(fb)
    st["step"] = "quantity"
    pending[uid] = st
    await update.message.reply_text(
        f"📸 Screenshot ({len(fb)} bytes).\n\n📊 <b>Quantity</b>",
        parse_mode="HTML", reply_markup=cancel_menu())

async def cmd_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    pending.pop(update.effective_user.id, None)
    await update.message.reply_text("❌ Cancelled.", reply_markup=main_menu(update.effective_user.id))

# ============================================================
# MAIN — Python 3.14 compatible event loop setup
# ============================================================
async def post_init(app):
    asyncio.create_task(daily_export_worker(app))
    asyncio.create_task(keep_alive_worker())

def _ensure_event_loop():
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            raise RuntimeError
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop

def main():
    _ensure_event_loop()
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(CommandHandler("cancel", cmd_cancel))
    print(f"💀 {BOT_NAME} — running (Py {os.sys.version.split()[0]})")
    app.run_polling(allowed_updates=Update.ALL_TYPES, close_loop=False)

if __name__ == "__main__":
    main()
