import os
import sqlite3
import pandas as pd
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from mailer.mailer import send_newsletter, generate_html_email

load_dotenv()

app = FastAPI(title="AI Radar API")

# CORS to allow Next.js on port 3000
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OUTPUTS_DIR = Path("outputs")
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = OUTPUTS_DIR / "ai_radar.db"


class BriefUpdateRequest(BaseModel):
    content: str


class NewsletterRequest(BaseModel):
    md_content: str
    subject: str
    recipients: list[str]
    gmail_user: str
    gmail_password: str
    sender_name: str = "AI Radar"
    intro_note: str = ""
    base_url: str = ""


@app.get("/api/config")
def get_config():
    """Return default configuration from .env"""
    load_dotenv()
    return {
        "gmail_user": os.getenv("GMAIL_USER", ""),
        # We don't return the password for security
        "recipients": os.getenv("EMAIL_RECIPIENTS", ""),
        "base_url": os.getenv("EMAIL_BASE_URL", "http://localhost:8501"),
        "sender_name": os.getenv("EMAIL_SENDER_NAME", "AI Radar"),
    }


@app.get("/api/briefs")
def list_briefs():
    """List all available Markdown brief files"""
    if not OUTPUTS_DIR.exists():
        return []
    
    files = list(OUTPUTS_DIR.glob("*brief_*.md"))
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    
    return [
        {
            "filename": f.name,
            "modified": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        } 
        for f in files
    ]


@app.get("/api/briefs/{filename}")
def get_brief(filename: str):
    """Get the raw markdown content of a brief"""
    file_path = OUTPUTS_DIR / filename
    if not file_path.exists() or file_path.parent != OUTPUTS_DIR:
        raise HTTPException(status_code=404, detail="Brief not found")
        
    content = file_path.read_text(encoding="utf-8")
    return {"content": content}


@app.put("/api/briefs/{filename}")
def update_brief(filename: str, req: BriefUpdateRequest):
    """Update the raw markdown content of a brief"""
    file_path = OUTPUTS_DIR / filename
    if not file_path.exists() or file_path.parent != OUTPUTS_DIR:
        raise HTTPException(status_code=404, detail="Brief not found")
        
    file_path.write_text(req.content, encoding="utf-8")
    return {"success": True}


@app.post("/api/newsletter/preview")
def preview_newsletter(req: NewsletterRequest):
    """Generate HTML preview for a single arbitrary recipient"""
    try:
        html = generate_html_email(
            md_content=req.md_content,
            base_url=req.base_url,
            intro_note=req.intro_note,
            recipient_email=req.gmail_user  # Default to sender for preview
        )
        return {"html": html}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/newsletter/send")
def send_email(req: NewsletterRequest):
    """Send the newsletter to all recipients"""
    load_dotenv()
    password = req.gmail_password or os.getenv("GMAIL_APP_PASSWORD", "")
    
    result = send_newsletter(
        md_content=req.md_content,
        subject=req.subject,
        recipients=req.recipients,
        gmail_user=req.gmail_user,
        gmail_password=password,
        sender_name=req.sender_name,
        intro_note=req.intro_note,
        base_url=req.base_url,
    )
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])
    return result


@app.get("/api/runs")
def get_runs():
    """Get latest pipeline execution history"""
    if not DB_PATH.exists():
        return []
    try:
        conn = sqlite3.connect(str(DB_PATH))
        df = pd.read_sql_query(
            "SELECT run_id, started_at, completed_at, mode, "
            "total_fetched, total_in_brief FROM pipeline_runs "
            "ORDER BY started_at DESC LIMIT 50",
            conn,
        )
        conn.close()
        return df.to_dict(orient="records")
    except Exception as e:
        print(f"Error reading DB: {e}")
        return []

@app.get("/api/ratings")
def get_ratings():
    """Proxy the ratings from Google Apps Script"""
    base_url = os.getenv("EMAIL_BASE_URL", "")
    if "script.google.com" in base_url:
        import urllib.request, json
        try:
            req = urllib.request.urlopen(f"{base_url}?action=get_ratings", timeout=10)
            raw = req.read().decode()
            return json.loads(raw)
        except Exception as e:
            return {"error": str(e)}
    # Fallback to local
    try:
        from mailer.ratings_db import get_ratings, init_ratings_table
        init_ratings_table()
        return get_ratings()
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    import uvicorn
    # Make sure we start the FastAPI server on port 8000
    uvicorn.run("api_server:app", host="0.0.0.0", port=8000, reload=True)
