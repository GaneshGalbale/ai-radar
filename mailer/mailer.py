"""
email/mailer.py
---------------
AI Radar — Email Newsletter Dispatcher

Parses a brief Markdown file → renders a beautiful HTML email →
sends it via Gmail SMTP (App Password / Google Workspace).

Usage:
    from email.mailer import generate_html_email, send_newsletter
"""

from __future__ import annotations

import re
import smtplib
from collections import OrderedDict
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

# ─────────────────────────────────────────────────────────────
# Category Config
# ─────────────────────────────────────────────────────────────

CAT_COLOR: dict[str, str] = {
    "AI Models / LLMs":     "#4f46e5",
    "AI Agents / Chatbots": "#7c3aed",
    "RAG / Infra":          "#0891b2",
    "Video Generation":     "#e11d48",
    "Image Generation":     "#d97706",
    "Open Source":          "#059669",
    "Industry News":        "#475569",
    "AI Industry News":     "#475569",
    "GEO":                  "#0369a1",
}
DEFAULT_COLOR = "#6366f1"

CAT_EMOJI: dict[str, str] = {
    "AI Models / LLMs":     "🧠",
    "AI Agents / Chatbots": "🤖",
    "RAG / Infra":          "🏗️",
    "Video Generation":     "🎬",
    "Image Generation":     "🖼️",
    "Open Source":          "🔓",
    "Industry News":        "💼",
    "AI Industry News":     "💼",
    "GEO":                  "🔍",
}
DEFAULT_EMOJI = "📌"


# ─────────────────────────────────────────────────────────────
# Brief Markdown Parser
# ─────────────────────────────────────────────────────────────

def parse_brief_markdown(md: str) -> dict:
    """Parse AI Radar brief markdown into a structured dict."""
    result: dict = {
        "date": "", "coverage": "", "signal": "",
        "categories": OrderedDict(),
        "trend_bullets": [], "overall_insight": "",
        "watchlist": [],
        "run_id": "", "generated": "", "items_in_brief": "", "sources": "",
    }

    lines = md.splitlines()
    cur_section = None
    cur_cat: Optional[str] = None
    cur_art: Optional[dict] = None

    def _flush():
        nonlocal cur_art
        if cur_art and cur_cat:
            result["categories"].setdefault(cur_cat, [])
            result["categories"][cur_cat].append(cur_art)
            cur_art = None

    for raw in lines:
        s = raw.strip()

        # ── Header meta ──────────────────────────────────────
        if s.startswith("**Date:**"):
            result["date"] = s.replace("**Date:**", "").strip().rstrip("\\").strip()
        elif s.startswith("**Coverage:**"):
            result["coverage"] = s.replace("**Coverage:**", "").strip().rstrip("\\").strip()

        # ── Section detection ─────────────────────────────────
        elif "This Week" in s and s.startswith("## "):
            cur_section = "signal"
        elif "Top Updates" in s and s.startswith("## "):
            cur_section = "updates"
        elif "Trend Synthesis" in s and s.startswith("## "):
            _flush(); cur_section = "trend"
        elif "Watchlist" in s and s.startswith("## "):
            _flush(); cur_section = "watchlist"
        elif "Pipeline Metadata" in s and s.startswith("## "):
            _flush(); cur_section = "meta"

        # ── Signal ───────────────────────────────────────────
        elif cur_section == "signal" and s.startswith("> "):
            result["signal"] = s[2:].strip()

        # ── Category header (###) ─────────────────────────────
        elif cur_section == "updates" and s.startswith("### "):
            _flush()
            raw_cat = s[4:].strip()
            # Strip leading emoji characters
            cur_cat = re.sub(
                r'^[\U0001F000-\U0001FFFF\U00002600-\U000027BF\s]+', '', raw_cat
            ).strip()

        # ── Article header (####) ─────────────────────────────
        elif cur_section == "updates" and s.startswith("#### ["):
            _flush()
            m = re.match(r"#### \[(.+?)\]\((.+?)\)", s)
            if m:
                cur_art = dict(
                    title=m.group(1), url=m.group(2),
                    source="", score="",
                    what_happened="", why_it_matters="", takeaway="",
                )

        elif cur_art:
            if s.startswith("*Source:"):
                m = re.match(r"\*Source: (.+?) · Score: (.+?)\*", s)
                if m:
                    cur_art["source"] = m.group(1)
                    cur_art["score"] = m.group(2)
            elif s.startswith("**What Happened:**"):
                cur_art["what_happened"] = s.split("**What Happened:**", 1)[-1].strip()
            elif s.startswith("**Why It Matters:**"):
                cur_art["why_it_matters"] = s.split("**Why It Matters:**", 1)[-1].strip()
            elif s.startswith("**Takeaway:**"):
                cur_art["takeaway"] = s.split("**Takeaway:**", 1)[-1].strip()

        # ── Trend ─────────────────────────────────────────────
        elif cur_section == "trend":
            if s.startswith("- "):
                result["trend_bullets"].append(s[2:].strip())
            elif s.startswith("**Overall Insight:**"):
                result["overall_insight"] = s.split("**Overall Insight:**", 1)[-1].strip()

        # ── Watchlist ─────────────────────────────────────────
        elif cur_section == "watchlist" and s.startswith("- **["):
            m = re.match(r"- \*\*\[(.+?)\]\((.+?)\)\*\* — (.+?) \| (.+?) \*\(score: (.+?)\)\*", s)
            if m:
                result["watchlist"].append(dict(
                    title=m.group(1), url=m.group(2),
                    source=m.group(3), category=m.group(4), score=m.group(5),
                ))

        # ── Metadata ──────────────────────────────────────────
        elif cur_section == "meta":
            if "**Run ID:**" in s:
                m = re.search(r"`(.+?)`", s)
                if m: result["run_id"] = m.group(1)
            elif "**Generated:**" in s:
                result["generated"] = s.split("**Generated:**", 1)[-1].strip()
            elif "**Items in brief:**" in s:
                result["items_in_brief"] = s.split("**Items in brief:**", 1)[-1].strip()
            elif "**Sources:**" in s:
                result["sources"] = s.split("**Sources:**", 1)[-1].strip()

    _flush()
    return result


# ─────────────────────────────────────────────────────────────
# Score Badge Helper
# ─────────────────────────────────────────────────────────────

def _score_color(score_str: str) -> tuple[str, str]:
    """Return (bg_color, text_color) based on score."""
    try:
        v = float(score_str.replace("/10", "").strip())
        if v >= 7.0:  return "#dcfce7", "#15803d"
        if v >= 5.5:  return "#fef9c3", "#854d0e"
        return "#f1f5f9", "#475569"
    except Exception:
        return "#ede9fe", "#5b21b6"


# ─────────────────────────────────────────────────────────────
# HTML Section Builders  —  Minimal B&W theme
# ─────────────────────────────────────────────────────────────

def _html_wrap(body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>AI Radar — Brief</title>
</head>
<body style="margin:0;padding:0;background:#ffffff;
             font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;
             -webkit-font-smoothing:antialiased;">
  <table width="100%" cellpadding="0" cellspacing="0" border="0"
         style="background:#ffffff;">
    <tr><td>
      <table width="100%" cellpadding="0" cellspacing="0" border="0"
             style="width:100%;background:#ffffff;">
        {body}
      </table>
    </td></tr>
  </table>
</body>
</html>"""


def _sec_header(data: dict) -> str:
    date = data.get("date") or datetime.now(timezone.utc).strftime("%B %d, %Y")
    cov  = data.get("coverage", "Last 4 days")
    return f"""
    <tr><td style="background:#111111;padding:40px;text-align:center;">
      <p style="margin:0 0 10px;font-size:10px;font-weight:600;letter-spacing:3px;
                text-transform:uppercase;color:#888888;">
        INTERNAL INTELLIGENCE BRIEF
      </p>
      <h1 style="margin:0;font-size:32px;font-weight:700;color:#ffffff;
                 letter-spacing:-0.5px;line-height:1;">
        AI Radar
      </h1>
      <p style="margin:10px 0 24px;font-size:13px;color:#888888;letter-spacing:0.2px;">
        Curated AI intelligence for your team
      </p>
      <div>
        <span style="display:inline-block;border:1px solid #333333;
              padding:5px 14px;font-size:11px;color:#aaaaaa;margin:3px;">
          {date}
        </span>
        <span style="display:inline-block;border:1px solid #333333;
              padding:5px 14px;font-size:11px;color:#aaaaaa;margin:3px;">
          {cov}
        </span>
      </div>
    </td></tr>"""


def _sec_signal(data: dict) -> str:
    sig = data.get("signal", "")
    if not sig: return ""
    return f"""
    <tr><td style="background:#1a1a1a;padding:32px 40px;">
      <p style="margin:0 0 12px;font-size:9px;font-weight:700;letter-spacing:3px;
                text-transform:uppercase;color:#666666;">THIS WEEK'S SIGNAL</p>
      <div style="border-left:2px solid #555555;padding-left:16px;">
        <p style="margin:0;font-size:16px;line-height:1.7;color:#dddddd;
                  font-style:italic;font-family:Georgia,'Times New Roman',serif;">
          {sig}
        </p>
      </div>
    </td></tr>"""


def _sec_intro(note: str) -> str:
    if not note: return ""
    return f"""
    <tr><td style="background:#f7f7f7;border-left:3px solid #333333;
                   padding:20px 40px;">
      <p style="margin:0 0 6px;font-size:9px;font-weight:700;color:#444444;
                letter-spacing:2px;text-transform:uppercase;">EDITOR'S NOTE</p>
      <p style="margin:0;font-size:14px;line-height:1.7;color:#333333;">{note}</p>
    </td></tr>"""


def _sec_updates_divider() -> str:
    return """
    <tr><td style="background:#ffffff;padding:28px 40px 8px;">
      <p style="margin:0 0 10px;font-size:9px;font-weight:700;letter-spacing:3px;
                text-transform:uppercase;color:#999999;">TOP UPDATES</p>
      <div style="height:1px;background:#e0e0e0;"></div>
    </td></tr>"""


def _sec_category(cat: str, articles: list) -> str:
    emoji = CAT_EMOJI.get(cat, "")
    cards = "".join(_article_card(a) for a in articles)
    return f"""
    <tr><td style="background:#ffffff;padding:20px 40px 4px;">
      <p style="margin:0;font-size:10px;font-weight:700;color:#222222;
                text-transform:uppercase;letter-spacing:2px;
                border-bottom:2px solid #111111;padding-bottom:6px;
                display:inline-block;">
        {cat}
      </p>
    </td></tr>
    {cards}"""


def _article_card(art: dict) -> str:
    title = art.get("title", "Untitled")
    url   = art.get("url", "#")
    src   = art.get("source", "")
    score = art.get("score", "")
    what  = art.get("what_happened", "")
    why   = art.get("why_it_matters", "")
    tw    = art.get("takeaway", "")

    meta_parts = []
    if src:   meta_parts.append(src)
    if score: meta_parts.append(f"Score: {score}")
    meta_line = " &nbsp;·&nbsp; ".join(meta_parts)

    what_row = (f'<p style="margin:0 0 8px;font-size:13px;line-height:1.65;color:#444444;">'
                f'<strong style="color:#111111;">What Happened: </strong>{what}</p>') if what else ""
    why_row  = (f'<p style="margin:0 0 8px;font-size:13px;line-height:1.65;color:#444444;">'
                f'<strong style="color:#111111;">Why It Matters: </strong>{why}</p>') if why else ""
    tw_box   = (f'<div style="background:#f7f7f7;border-left:2px solid #333333;'
                f'padding:10px 14px;margin-top:8px;">'
                f'<p style="margin:0;font-size:12px;line-height:1.6;color:#333333;">'
                f'<strong>Takeaway: </strong>{tw}</p></div>') if tw else ""

    return f"""
    <tr><td style="padding:8px 40px 16px;">
      <table width="100%" cellpadding="0" cellspacing="0" border="0"
             style="border:1px solid #e0e0e0;border-left:3px solid #111111;">
        <tr><td style="padding:18px 20px 10px;">
          <a href="{url}" style="text-decoration:none;">
            <p style="margin:0 0 6px;font-size:15px;font-weight:700;
                      line-height:1.4;color:#111111;">{title}</p>
          </a>
          <p style="margin:0 0 12px;font-size:11px;color:#888888;">{meta_line}</p>
        </td></tr>
        <tr><td style="padding:0 20px 6px;">
          {what_row}{why_row}
        </td></tr>
        {"<tr><td style='padding:0 20px 18px;'>"+tw_box+"</td></tr>" if tw_box else
          "<tr><td style='padding:0 0 8px;'></td></tr>"}
      </table>
    </td></tr>"""


def _sec_trend(data: dict) -> str:
    bullets = data.get("trend_bullets", [])
    insight = data.get("overall_insight", "")

    bul_html = "".join(
        f"""<tr><td style="padding:5px 0;">
          <table cellpadding="0" cellspacing="0"><tr>
            <td width="14" style="vertical-align:top;padding-top:6px;color:#888888;">—</td>
            <td style="font-size:13px;line-height:1.65;color:#cccccc;padding-left:8px;">{b}</td>
          </tr></table>
        </td></tr>"""
        for b in bullets
    )

    ins_html = f"""
    <tr><td style="padding-top:16px;">
      <div style="border:1px solid #333333;padding:16px 18px;">
        <p style="margin:0 0 6px;font-size:9px;font-weight:700;color:#666666;
                  text-transform:uppercase;letter-spacing:2px;">Overall Insight</p>
        <p style="margin:0;font-size:14px;line-height:1.7;color:#dddddd;
                  font-style:italic;font-family:Georgia,serif;">{insight}</p>
      </div>
    </td></tr>""" if insight else ""

    return f"""
    <tr><td style="background:#1a1a1a;padding:32px 40px;">
      <p style="margin:0 0 18px;font-size:9px;font-weight:700;letter-spacing:3px;
                text-transform:uppercase;color:#666666;">TREND SYNTHESIS</p>
      <table width="100%" cellpadding="0" cellspacing="0">{bul_html}{ins_html}</table>
    </td></tr>"""


def _sec_watchlist(data: dict) -> str:
    items = data.get("watchlist", [])
    if not items: return ""

    rows = "".join(f"""
      <tr><td style="padding:9px 0;border-bottom:1px solid #e8e8e8;">
        <table width="100%" cellpadding="0" cellspacing="0"><tr>
          <td>
            <a href="{it.get('url','#')}" style="font-size:13px;font-weight:600;
               color:#111111;text-decoration:none;line-height:1.4;">{it.get('title','')}</a>
            <p style="margin:3px 0 0;font-size:11px;color:#999999;">
              {it.get('source','')} &nbsp;·&nbsp; {it.get('category','')}
            </p>
          </td>
          <td width="50" style="text-align:right;vertical-align:top;">
            <span style="font-size:11px;color:#888888;white-space:nowrap;">
              {it.get('score','')}
            </span>
          </td>
        </tr></table>
      </td></tr>"""
      for it in items)

    return f"""
    <tr><td style="background:#f7f7f7;padding:28px 40px;border-top:1px solid #e0e0e0;">
      <p style="margin:0 0 4px;font-size:9px;font-weight:700;letter-spacing:3px;
                text-transform:uppercase;color:#999999;">WATCHLIST</p>
      <p style="margin:0 0 14px;font-size:12px;color:#888888;font-style:italic;">
        Items worth monitoring over the next 30–60 days.</p>
      <table width="100%" cellpadding="0" cellspacing="0">{rows}</table>
    </td></tr>"""


def _sec_rating(base_url: str, run_id: str, recipient_email: str = "") -> str:
    from urllib.parse import quote
    RATINGS = [
        ("5", "★★★★★", "Excellent"),
        ("4", "★★★★☆", "Good"),
        ("3", "★★★☆☆", "Average"),
        ("2", "★★☆☆☆", "Below Average"),
        ("1", "★☆☆☆☆", "Not Useful"),
    ]
    # Append user= so Google Sheets / dashboard shows who rated
    user_param = f"&user={quote(recipient_email)}" if recipient_email else ""
    buttons = "".join(f"""
      <tr><td style="padding:4px 0;">
        <a href="{base_url}?rate={score}&brief_id={run_id}{user_param}"
           style="display:block;text-decoration:none;background:#ffffff;
                  border:1px solid #cccccc;padding:11px 16px;
                  font-size:13px;color:#222222;">
          <span style="font-size:13px;color:#333333;letter-spacing:2px;">{stars}</span>
          &nbsp;&nbsp;{label}
        </a>
      </td></tr>"""
      for score, stars, label in RATINGS)

    return f"""
    <tr><td style="background:#ffffff;padding:36px 40px;border-top:1px solid #e0e0e0;">
      <table width="100%" cellpadding="0" cellspacing="0" border="0"
             style="max-width:360px;margin:0 auto;">
        <tr><td style="text-align:center;padding-bottom:20px;">
          <p style="margin:0 0 6px;font-size:9px;font-weight:700;letter-spacing:3px;
                    text-transform:uppercase;color:#999999;">RATE THIS BRIEF</p>
          <p style="margin:0;font-size:13px;color:#666666;line-height:1.6;">
            One click — helps us improve future editions.
          </p>
        </td></tr>
        {buttons}
      </table>
    </td></tr>"""


def _sec_footer(data: dict) -> str:
    run_id = data.get("run_id", "—")
    gen    = data.get("generated", "—")
    n      = data.get("items_in_brief", "—")
    src    = data.get("sources", "—")
    return f"""
    <tr><td style="background:#111111;padding:24px 40px;text-align:center;">
      <p style="margin:0 0 4px;font-size:11px;color:#555555;">
        Run: {run_id} &nbsp;·&nbsp; Generated: {gen}
      </p>
      <p style="margin:0 0 4px;font-size:11px;color:#555555;">
        {n} items &nbsp;·&nbsp; {src}
      </p>
      <p style="margin:12px 0 0;font-size:10px;color:#444444;letter-spacing:1px;
                text-transform:uppercase;">
        AI Radar — Automated Intelligence Pipeline
      </p>
    </td></tr>"""







# ─────────────────────────────────────────────────────────────
# Public: generate_html_email
# ─────────────────────────────────────────────────────────────

def generate_html_email(
    md_content: str,
    intro_note: str = "",
    base_url: str = "http://localhost:8501",
    sender_name: str = "AI Radar",
    recipient_email: str = "",
) -> str:
    """
    Convert a brief Markdown string into a full HTML email.

    Args:
        md_content:      Raw markdown content of the brief.
        intro_note:      Optional editor's note (human-in-loop).
        base_url:        URL for rating links (Google Apps Script web app URL).
        sender_name:     Sender display name shown in footer.
        recipient_email: The specific recipient's email — baked into their
                         rating link so you can see who rated what.

    Returns:
        Full HTML string ready to send.
    """
    data   = parse_brief_markdown(md_content)
    run_id = data.get("run_id", "unknown")

    sections = [
        _sec_header(data),
        _sec_signal(data),
        _sec_intro(intro_note),
        _sec_updates_divider(),
    ]

    for cat, articles in data["categories"].items():
        sections.append(_sec_category(cat, articles))

    sections += [
        _sec_trend(data),
        _sec_watchlist(data),
        _sec_rating(base_url, run_id, recipient_email),
        _sec_footer(data),
    ]

    return _html_wrap("".join(sections))


# ─────────────────────────────────────────────────────────────
# Public: send_newsletter
# ─────────────────────────────────────────────────────────────

def send_newsletter(
    md_content: str,
    subject: str,
    recipients: list[str],
    gmail_user: str,
    gmail_password: str,
    sender_name: str = "AI Radar",
    intro_note: str = "",
    base_url: str = "",
) -> dict:
    """
    Send personalised newsletter emails — one per recipient.

    Each recipient gets their own copy of the HTML with their email
    baked into the rating links, so you can see who gave each rating.

    Works with Gmail / Google Workspace + App Password.

    Returns:
        {"success": True/False, "message": "...", "sent": N, "failed": [emails]}
    """
    if not recipients:
        return {"success": False, "message": "No recipients specified.", "sent": 0, "failed": []}

    plain = "This email requires an HTML-capable client. Please view in a modern email app."
    sent_count = 0
    failed: list[str] = []

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(gmail_user, gmail_password)

            for recipient in recipients:
                try:
                    # Generate a personalised copy for this recipient
                    html = generate_html_email(
                        md_content,
                        intro_note=intro_note,
                        base_url=base_url,
                        sender_name=sender_name,
                        recipient_email=recipient,
                    )
                    msg = MIMEMultipart("alternative")
                    msg["Subject"] = subject
                    msg["From"]    = f"{sender_name} <{gmail_user}>"
                    msg["To"]      = recipient
                    msg.attach(MIMEText(plain, "plain"))
                    msg.attach(MIMEText(html,  "html"))
                    server.sendmail(gmail_user, [recipient], msg.as_string())
                    sent_count += 1
                except Exception as e:
                    failed.append(f"{recipient} ({e})")

    except smtplib.SMTPAuthenticationError:
        return {
            "success": False,
            "message": (
                "Authentication failed. Make sure you are using a Gmail App Password "
                "(not your account password). "
                "Generate one at: myaccount.google.com/apppasswords"
            ),
            "sent": 0,
            "failed": recipients,
        }
    except Exception as e:
        return {"success": False, "message": f"SMTP error: {e}", "sent": sent_count, "failed": failed}

    if failed:
        return {
            "success": sent_count > 0,
            "message": f"Sent to {sent_count} recipient(s). Failed: {', '.join(failed)}",
            "sent": sent_count,
            "failed": failed,
        }
    return {"success": True, "message": f"Sent to {sent_count} recipient(s).", "sent": sent_count, "failed": []}

