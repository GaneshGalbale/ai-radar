"""
mailer/rating_server.py
-----------------------
Lightweight standalone HTTP server that handles one-click email ratings.

Run alongside Streamlit:
    conda run -n ai_radar python mailer/rating_server.py

How it works:
  • Email contains links like  http://<IP>:8502/?rate=5&brief_id=run_20260311_045855
  • User clicks the star → browser opens this server
  • Server saves rating to SQLite and returns a page that auto-closes in 1.5 sec
  • Set EMAIL_BASE_URL=http://<your-ip>:8502  in .env
"""

import os
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# Allow imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mailer.ratings_db import save_rating, init_ratings_table  # noqa: E402

PORT = int(os.getenv("RATING_SERVER_PORT", "8502"))

# ── Response page: auto-closes in 1.5 s ───────────────────────
THANKS_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Thanks!</title>
  <style>
    *{margin:0;padding:0;box-sizing:border-box}
    body{background:#111;color:#fff;font-family:'Helvetica Neue',Arial,sans-serif;
         display:flex;align-items:center;justify-content:center;height:100vh;}
    .box{text-align:center;padding:40px;}
    .check{font-size:48px;margin-bottom:16px;}
    h1{font-size:20px;font-weight:600;margin-bottom:8px;}
    p{font-size:13px;color:#888;}
  </style>
</head>
<body>
  <div class="box">
    <div class="check">✓</div>
    <h1>__LABEL__</h1>
    <p>Rating saved — closing automatically…</p>
  </div>
  <script>
    // Close the tab after 1.5 seconds
    setTimeout(function() {{
      window.close();
      // Fallback: go back if window.close() is blocked
      if (!window.closed) {{ history.back(); }}
    }}, 1500);
  </script>
</body>
</html>"""

LABELS = {
    "5": "★★★★★ Excellent",
    "4": "★★★★☆ Good",
    "3": "★★★☆☆ Average",
    "2": "★★☆☆☆ Below Average",
    "1": "★☆☆☆☆ Not Useful",
}

CORS_HEADERS = [
    ("Access-Control-Allow-Origin", "*"),
    ("Access-Control-Allow-Methods", "GET"),
]


class RatingHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        rate_val = params.get("rate",     [None])[0]
        brief_id = params.get("brief_id", ["unknown"])[0]

        if rate_val and rate_val.isdigit() and 1 <= int(rate_val) <= 5:
            try:
                save_rating(brief_id, int(rate_val))
                label = LABELS.get(rate_val, "Rated!")
            except Exception as e:
                label = f"Error saving: {e}"
        else:
            label = "Invalid rating"

        body = THANKS_PAGE.replace("__LABEL__", label).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()

    def log_message(self, fmt, *args):
        # Show minimal output: just the rating info
        if "rate=" in (args[0] if args else ""):
            print(f"  ★ Rating received: {args[0]}")


def run():
    init_ratings_table()
    server = HTTPServer(("0.0.0.0", PORT), RatingHandler)
    print(f"✅ AI Radar Rating Server running on http://0.0.0.0:{PORT}")
    print(f"   Set  EMAIL_BASE_URL=http://<your-ip>:{PORT}  in .env")
    print("   Press Ctrl+C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nRating server stopped.")


if __name__ == "__main__":
    run()
