"""
ui/app.py
---------
AI Radar — Streamlit UI

Views:
  • Brief Viewer     — browse generated briefs
  • 📧 Email Brief   — review → edit → send newsletter (human-in-loop)
  • 📊 Ratings       — team feedback dashboard
  • Pipeline Runs    — run history
"""

import os
import sys
import sqlite3

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from datetime import datetime
from pathlib import Path

# Allow imports from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

st.set_page_config(
    page_title="AI Radar",
    page_icon="🤖",
    layout="wide",
)

# ─────────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────────

OUTPUTS_DIR = Path("outputs")
DB_PATH     = OUTPUTS_DIR / "ai_radar.db"

# ─────────────────────────────────────────────────────────────
# Rating handler (query-param based — no extra server needed)
# ─────────────────────────────────────────────────────────────

def _handle_rating_redirect() -> bool:
    """
    If the page is opened with ?rate=N&brief_id=X, save the rating and
    show a confirmation screen. Returns True if this is a rating page load.
    """
    params = st.query_params
    if "rate" not in params:
        return False

    try:
        score    = int(params["rate"])
        brief_id = params.get("brief_id", "unknown")

        if score < 1 or score > 5:
            st.error("Invalid rating.")
            return True

        # Save to DB
        from mailer.ratings_db import save_rating, get_avg_rating
        save_rating(brief_id, score)
        avg = get_avg_rating(brief_id)

        STARS = {5: "⭐⭐⭐⭐⭐", 4: "⭐⭐⭐⭐", 3: "⭐⭐⭐", 2: "⭐⭐", 1: "⭐"}
        LABELS = {5: "Excellent", 4: "Really Good", 3: "It's Okay", 2: "Below Average", 1: "Not Useful"}
        COLOR  = {5: "#059669",   4: "#10b981",     3: "#d97706",   2: "#f97316",      1: "#ef4444"}

        st.markdown(f"""
        <div style="min-height:100vh;display:flex;align-items:center;justify-content:center;
                    background:#f8fafc;font-family:'Helvetica Neue',Arial,sans-serif;">
          <div style="background:#fff;border-radius:20px;padding:56px 48px;text-align:center;
                      max-width:480px;box-shadow:0 8px 40px rgba(0,0,0,0.10);
                      border-top:6px solid {COLOR[score]};">
            <div style="font-size:52px;margin-bottom:16px;">{STARS[score]}</div>
            <h1 style="font-size:26px;font-weight:800;color:#0f172a;margin:0 0 8px;">
              Thanks for your feedback!
            </h1>
            <p style="font-size:16px;color:#64748b;margin:0 0 24px;">
              You rated today's AI Radar brief:<br>
              <strong style="color:{COLOR[score]};font-size:20px;">{LABELS[score]}</strong>
            </p>
            {"<p style='font-size:14px;color:#94a3b8;margin:0;'>Team average so far: <strong>" + str(avg) + " / 5</strong></p>" if avg else ""}
            <br>
            <a href="/" style="display:inline-block;background:#4f46e5;color:#fff;
               border-radius:10px;padding:12px 28px;font-size:14px;font-weight:600;
               text-decoration:none;margin-top:8px;">
              ← Back to AI Radar
            </a>
          </div>
        </div>
        """, unsafe_allow_html=True)
        return True

    except Exception as e:
        st.error(f"Could not save rating: {e}")
        return True


# ─────────────────────────────────────────────────────────────
# Handle rating redirect FIRST (before any sidebar code)
# ─────────────────────────────────────────────────────────────
if _handle_rating_redirect():
    st.stop()


# ─────────────────────────────────────────────────────────────
# DB helpers
# ─────────────────────────────────────────────────────────────

def get_brief_files() -> list[Path]:
    if not OUTPUTS_DIR.exists():
        return []
    files = list(OUTPUTS_DIR.glob("*brief_*.md"))
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    return files


def get_pipeline_runs() -> pd.DataFrame:
    if not DB_PATH.exists():
        return pd.DataFrame()
    try:
        conn = sqlite3.connect(str(DB_PATH))
        df   = pd.read_sql_query(
            "SELECT run_id, started_at, completed_at, mode, "
            "total_fetched, total_in_brief FROM pipeline_runs "
            "ORDER BY started_at DESC LIMIT 50",
            conn,
        )
        conn.close()
        return df
    except Exception as e:
        st.error(f"Error reading database: {e}")
        return pd.DataFrame()


# ─────────────────────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────────────────────

st.sidebar.markdown("""
<div style="padding:4px 0 16px;">
  <h2 style="margin:0;font-size:22px;font-weight:900;color:#1e293b;">🤖 AI Radar</h2>
  <p style="margin:2px 0 0;font-size:12px;color:#64748b;letter-spacing:1px;">
    INTERNAL INTELLIGENCE VIEWER
  </p>
</div>
""", unsafe_allow_html=True)

st.sidebar.divider()

VIEW_MODES = ["📄 Brief Viewer", "📧 Email Brief", "📊 Ratings", "⚙️ Pipeline Runs"]
view_mode  = st.sidebar.radio("Navigation", VIEW_MODES, label_visibility="collapsed")

st.sidebar.divider()
st.sidebar.caption("🤖 AI Radar · Intelligence Pipeline")


# ═════════════════════════════════════════════════════════════
# VIEW: Brief Viewer
# ═════════════════════════════════════════════════════════════

if view_mode == "📄 Brief Viewer":
    st.title("📄 Brief Viewer")

    briefs = get_brief_files()
    if not briefs:
        st.info("No briefs found in the `outputs/` directory.")
    else:
        brief_options = {}
        for b in briefs:
            mtime = datetime.fromtimestamp(b.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            brief_options[f"{b.name}  ({mtime})"] = b

        selected_display = st.sidebar.selectbox("Select a Brief:", list(brief_options.keys()))
        selected_file    = brief_options[selected_display]

        if st.sidebar.button("🔄 Refresh List"):
            st.rerun()

        try:
            content = selected_file.read_text(encoding="utf-8")
            st.markdown(content)
        except Exception as e:
            st.error(f"Could not read {selected_file.name}: {e}")


# ═════════════════════════════════════════════════════════════
# VIEW: Email Brief  (Human-in-the-Loop)
# ═════════════════════════════════════════════════════════════

elif view_mode == "📧 Email Brief":
    st.title("📧 Email Brief")
    st.caption("Review, personalise, and send the AI Radar newsletter to your team.")

    briefs = get_brief_files()
    if not briefs:
        st.warning("No briefs found. Run the pipeline first.")
        st.stop()

    # ── Config from .env ──────────────────────────────────────
    from dotenv import load_dotenv
    from mailer.mailer import generate_html_email
    load_dotenv()

    default_gmail_user  = os.getenv("GMAIL_USER", "")
    default_gmail_pass  = os.getenv("GMAIL_APP_PASSWORD", "")
    default_recipients  = os.getenv("EMAIL_RECIPIENTS", "")
    default_base_url    = os.getenv("EMAIL_BASE_URL", "http://localhost:8501")
    default_sender_name = os.getenv("EMAIL_SENDER_NAME", "AI Radar")

    # ── Two-column layout ─────────────────────────────────────
    col_left, col_right = st.columns([1, 1.4], gap="large")

    with col_left:
        st.subheader("🛠️ Compose")

        # Brief selection
        brief_options = {}
        for b in briefs:
            mtime = datetime.fromtimestamp(b.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            brief_options[f"{b.name}  ({mtime})"] = b

        selected_display = st.selectbox(
            "Select Brief to Send", list(brief_options.keys()),
            help="Choose which brief to email your team."
        )
        selected_file = brief_options[selected_display]
        raw_md = selected_file.read_text(encoding="utf-8")

        st.divider()

        # ── Editable brief content ────────────────────────────
        # Persist edits in session_state so they survive reruns
        editor_key = f"brief_editor_{selected_display}"
        if editor_key not in st.session_state:
            st.session_state[editor_key] = raw_md

        with st.expander("✏️ Edit Brief Content", expanded=False):
            st.caption(
                "Edit the Markdown below before sending. "
                "Changes update the preview live. "
                "Click **Save** to write edits back to the file."
            )
            edited = st.text_area(
                "Brief content (Markdown)",
                value=st.session_state[editor_key],
                height=420,
                label_visibility="collapsed",
            )
            st.session_state[editor_key] = edited

            col_save, col_reset = st.columns([1, 1])
            with col_save:
                if st.button("💾 Save edits to file", use_container_width=True):
                    selected_file.write_text(edited, encoding="utf-8")
                    st.success("Saved to disk!")
            with col_reset:
                if st.button("↩️ Reset to original", use_container_width=True):
                    st.session_state[editor_key] = raw_md
                    st.rerun()

        # md_content always reflects current editor state
        md_content = st.session_state[editor_key]


        st.divider()

        subject = st.text_input(
            "Subject Line",
            value=f"🤖 AI Radar — {datetime.now().strftime('%B %d, %Y')}",
            help="This will appear as the email subject.",
        )

        intro_note = st.text_area(
            "Editor's Intro Note (optional)",
            placeholder=(
                "Good morning team! Here's your AI Radar brief for this week. "
                "Top picks: Claude's code review tool and Microsoft's Copilot pivot."
            ),
            height=110,
            help="A personalised note from you — rendered as a highlighted box at the top of the email.",
        )

        st.divider()

        recipients_input = st.text_area(
            "Recipients (one per line or comma-separated)",
            value=default_recipients.replace(",", "\n"),
            height=100,
            placeholder="alice@company.com\nbob@company.com\nai-team@company.com",
        )
        recipients = [
            r.strip() for r in
            recipients_input.replace(",", "\n").splitlines()
            if r.strip()
        ]

        st.divider()
        st.subheader("🔐 Gmail SMTP")

        with st.expander("Gmail / Google Workspace credentials", expanded=not default_gmail_user):
            st.markdown("""
            **Setup (one time):**
            1. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
            2. Create an App Password → select *Mail* + *Other*
            3. Paste the 16-char password below (save to `.env` to avoid re-entering)
            """)

            gmail_user = st.text_input(
                "Gmail / Workspace email", value=default_gmail_user,
                placeholder="you@yourcompany.com",
            )
            gmail_pass = st.text_input(
                "App Password (16 chars)", value=default_gmail_pass,
                type="password",
                placeholder="xxxx xxxx xxxx xxxx",
            )
            base_url = st.text_input(
                "Streamlit App URL (for rating links)",
                value=default_base_url,
                placeholder="http://10.0.1.5:8501  or  https://your-app.company.com",
                help="The URL your team uses to open this Streamlit app. Rating links in the email will point here.",
            )

    # ── Right column: Preview ─────────────────────────────────
    with col_right:
        st.subheader("👁️ Email Preview")

        try:
            # generate_html_email already imported above
            html_preview = generate_html_email(
                md_content,
                intro_note=intro_note,
                base_url=base_url if "base_url" in dir() else default_base_url,
                sender_name=default_sender_name,
            )
            components.html(html_preview, height=700, scrolling=True)
        except Exception as e:
            st.error(f"Preview error: {e}")
            html_preview = ""

    # ── Send section ──────────────────────────────────────────
    st.divider()
    st.subheader("🚀 Send")

    # Pre-send checklist
    ready_checks = {
        "✅ Brief selected":    bool(selected_file),
        "✅ Subject set":       bool(subject.strip()),
        "✅ Recipients added":  bool(recipients),
        "✅ Gmail user set":    bool(gmail_user if "gmail_user" in dir() else default_gmail_user),
        "✅ App Password set":  bool(gmail_pass if "gmail_pass" in dir() else default_gmail_pass),
    }

    check_col1, check_col2, check_col3 = st.columns(3)
    items = list(ready_checks.items())
    for i, (label, ok) in enumerate(items):
        col = [check_col1, check_col2, check_col3][i % 3]
        col.markdown(f"{'✅' if ok else '❌'} {label.split(' ', 1)[1]}")

    all_ready = all(ready_checks.values())

    if all_ready:
        recipient_display = ", ".join(recipients[:3])
        if len(recipients) > 3:
            recipient_display += f" + {len(recipients)-3} more"

        st.info(f"**Ready to send** → `{subject}` to **{recipient_display}**")

        confirm = st.checkbox(
            f"I've reviewed the preview above and want to send to {len(recipients)} recipient(s).",
            key="send_confirm",
        )

        if confirm:
            if st.button("📨 Send Newsletter Now", type="primary", use_container_width=True):
                with st.spinner("Sending via Gmail SMTP…"):
                    from mailer.mailer import send_newsletter
                    result = send_newsletter(
                        md_content=md_content,
                        subject=subject,
                        recipients=recipients,
                        gmail_user=gmail_user,
                        gmail_password=gmail_pass,
                        sender_name=default_sender_name,
                        intro_note=intro_note,
                        base_url=base_url if "base_url" in dir() else default_base_url,
                    )

                if result["success"]:
                    st.success(f"🎉 {result['message']}")
                    st.balloons()
                else:
                    st.error(f"❌ {result['message']}")
    else:
        missing = [lbl for lbl, ok in ready_checks.items() if not ok]
        st.warning(f"Complete the setup before sending: {', '.join(m.split(' ', 1)[1] for m in missing)}")


# ═════════════════════════════════════════════════════════════
# VIEW: Ratings Dashboard
# ═════════════════════════════════════════════════════════════

elif view_mode == "📊 Ratings":
    st.title("📊 Newsletter Ratings")
    st.caption("Team feedback collected via the rating links in each email.")

    try:
        from dotenv import load_dotenv
        import os
        load_dotenv()
        default_base_url = os.getenv("EMAIL_BASE_URL", "http://localhost:8501")

        if "script.google.com" in default_base_url:
            import urllib.request, json
            req = urllib.request.urlopen(f"{default_base_url}?action=get_ratings", timeout=10)
            raw_response = req.read().decode()
            try:
                all_ratings = json.loads(raw_response)
            except json.JSONDecodeError:
                if "Page not found" in raw_response:
                    raise Exception("The Google Apps Script URL appears to be incorrect or the deployment was deleted (Google returned 404 Page Not Found). Please re-deploy and double check the URL.")
                else:
                    raise Exception("The Google Apps Script did not return JSON. Make sure you selected 'New version' when deploying.")
        else:
            from mailer.ratings_db import get_ratings, init_ratings_table
            init_ratings_table()
            all_ratings = get_ratings()
    except Exception as e:
        base_url_str = default_base_url if 'default_base_url' in locals() else 'unknown'
        st.error(f"Could not load ratings from {base_url_str}: {e}")
        all_ratings = []

    if not all_ratings:
        st.info("No ratings yet. Send your first newsletter and ask the team to rate it!")
    else:
        if isinstance(all_ratings, dict) and "error" in all_ratings:
            st.error(f"Google Apps Script Error: {all_ratings['error']}\n\nTo fix this: Create a new **Google Sheet**, go to **Extensions -> Apps Script**, and paste the code there instead. (Standalone scripts don't have an 'active spreadsheet').")
            st.stop()
            
        df = pd.DataFrame(all_ratings)
        df["score"] = pd.to_numeric(df["score"], errors="coerce")

        # ── Summary metrics ───────────────────────────────────
        avg  = round(df["score"].mean(), 1)
        total = len(df)
        best  = df["score"].max()

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Average Rating", f"{avg} / 5")
        m2.metric("Total Responses", total)
        m3.metric("Highest Score", f"{int(best) if not pd.isna(best) else 0} ⭐")

        # Breakdown
        LABELS = {5: "Excellent", 4: "Really Good", 3: "It's Okay", 2: "Below Avg", 1: "Not Useful"}
        counts = df["score"].value_counts().sort_index(ascending=False)
        pct    = (counts / total * 100).round(1)
        best_label = LABELS.get(int(counts.idxmax()), "—")
        m4.metric("Top Response", best_label)

        st.divider()

        # ── Score distribution ─────────────────────────────────
        st.subheader("Score Distribution")
        dist_col, raw_col = st.columns([1, 1.2])

        with dist_col:
            COLORS = {5: "#059669", 4: "#10b981", 3: "#d97706", 2: "#f97316", 1: "#ef4444"}
            for score in [5, 4, 3, 2, 1]:
                cnt = int(counts.get(score, 0))
                p   = float(pct.get(score, 0))
                bar_w = max(4, int(p * 2.5))
                stars = "⭐" * score
                st.markdown(f"""
                <div style="display:flex;align-items:center;gap:12px;margin:8px 0;">
                  <span style="width:90px;font-size:13px;font-weight:600;color:#374151;">
                    {stars}
                  </span>
                  <div style="flex:1;background:#e2e8f0;border-radius:4px;height:20px;">
                    <div style="width:{bar_w}%;background:{COLORS[score]};height:100%;
                                border-radius:4px;"></div>
                  </div>
                  <span style="width:60px;font-size:13px;color:#64748b;text-align:right;">
                    {cnt} ({p}%)
                  </span>
                </div>""", unsafe_allow_html=True)

        with raw_col:
            st.subheader("All Responses")
            # Map available columns, handling both local DB and Google Sheets format
            rename_map = {
                "brief_id": "Brief Run ID",
                "score":    "Score",
                "rated_at": "Rated At",
                "timestamp": "Rated At",
                "user":      "User",
                "user_email":"User",
            }
            display_df = df.rename(columns=rename_map)
            
            # Select only the columns that actually exist in the dataframe
            show_cols = [c for c in ["Brief Run ID", "Score", "Rated At", "User"] if c in display_df.columns]
            
            st.dataframe(display_df[show_cols], use_container_width=True, hide_index=True)

        if st.button("🔄 Refresh"):
            st.rerun()


# ═════════════════════════════════════════════════════════════
# VIEW: Pipeline Runs
# ═════════════════════════════════════════════════════════════

elif view_mode == "⚙️ Pipeline Runs":
    st.title("⚙️ Pipeline Run History")

    runs_df = get_pipeline_runs()
    if runs_df.empty:
        st.info("No pipeline run data available. Run the pipeline at least once.")
    else:
        st.dataframe(runs_df, use_container_width=True, hide_index=True)
        if st.button("🔄 Refresh Data"):
            st.rerun()
