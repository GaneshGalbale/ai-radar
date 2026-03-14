/**
 * AI Radar — Rating Web App & API
 * Deploy as: Web App → Execute as: Me → Who has access: Anyone
 */

const SHEET_NAME = "AI Radar Ratings";

function doGet(e) {
  const action = e.parameter.action || "rate";

  // ─── GET RATINGS API ──────────────────────────────────────────────────
  if (action === "get_ratings") {
    try {
      const ss = SpreadsheetApp.getActiveSpreadsheet();
      const sheet = ss.getSheetByName(SHEET_NAME);
      if (!sheet) {
        return ContentService.createTextOutput(JSON.stringify([]))
          .setMimeType(ContentService.MimeType.JSON);
      }
      const data = sheet.getDataRange().getValues();
      const headers = data[0];
      const rows = data.slice(1);
      
      const jsonArray = rows.map(r => {
        let obj = {};
        headers.forEach((h, i) => {
          obj[h] = r[i];
        });
        return obj;
      });
      // Sort newest first
      jsonArray.reverse();
      
      return ContentService.createTextOutput(JSON.stringify(jsonArray))
        .setMimeType(ContentService.MimeType.JSON);
    } catch (err) {
      return ContentService.createTextOutput(JSON.stringify({error: err.message}))
        .setMimeType(ContentService.MimeType.JSON);
    }
  }

  // ─── SAVE RATING ──────────────────────────────────────────────────────
  const rate     = e.parameter.rate     || "";
  const briefId  = e.parameter.brief_id || "unknown";
  const user     = e.parameter.user     || "anonymous";
  
  const LABELS   = { "5": "Excellent", "4": "Good", "3": "Average",
                     "2": "Below Average", "1": "Not Useful" };

  let saved = false;
  let label = "Invalid";

  if (["1","2","3","4","5"].includes(rate)) {
    label = LABELS[rate];
    try {
      const ss    = SpreadsheetApp.getActiveSpreadsheet();
      let sheet   = ss.getSheetByName(SHEET_NAME);
      if (!sheet) {
        sheet = ss.insertSheet(SHEET_NAME);
        sheet.appendRow(["timestamp", "brief_id", "score", "label", "user"]);
        sheet.getRange(1, 1, 1, 5).setFontWeight("bold");
      }
      sheet.appendRow([new Date(), briefId, parseInt(rate), label, user]);
      saved = true;
    } catch (err) {
      label = "Error: " + err.message;
    }
  }

  const STARS = { "5":"★★★★★", "4":"★★★★☆", "3":"★★★☆☆",
                  "2":"★★☆☆☆", "1":"★☆☆☆☆" };
  const stars = STARS[rate] || "";

  const html = HtmlService.createHtmlOutput(`<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Thanks!</title>
  <style>
    * { margin:0; padding:0; box-sizing:border-box; }
    body {
      background: #111; color: #fff;
      font-family: 'Helvetica Neue', Arial, sans-serif;
      display: flex; align-items: center; justify-content: center;
      height: 100vh; text-align: center;
    }
    .check { font-size: 52px; margin-bottom: 12px; }
    h1 { font-size: 22px; font-weight: 600; margin-bottom: 6px; }
    .stars { font-size: 28px; letter-spacing: 4px; color: #ffffff; }
    p { font-size: 13px; color: #777; margin-top: 8px; }
  </style>
</head>
<body>
  <div>
    <div class="check">✓</div>
    <div class="stars">${stars}</div>
    <h1>${label}</h1>
    <p>Rating saved — closing automatically…</p>
  </div>
  <script>setTimeout(function(){ window.close(); }, 1500);</script>
</body>
</html>`);

  html.setTitle("Thanks!");
  html.setXFrameOptionsMode(HtmlService.XFrameOptionsMode.ALLOWALL);
  return html;
}
