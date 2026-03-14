"use client";

import { useState, useEffect } from "react";

export default function Home() {
  const [activeTab, setActiveTab] = useState("viewer");
  const [briefs, setBriefs] = useState<any[]>([]);
  const [selectedBrief, setSelectedBrief] = useState<string>("");
  const [briefContent, setBriefContent] = useState("");
  const [ratings, setRatings] = useState<any[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [config, setConfig] = useState<any>(null);
  const [recipientsInput, setRecipientsInput] = useState("");
  const [status, setStatus] = useState("");
  const [previewHtml, setPreviewHtml] = useState("");

  const refreshBriefs = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/briefs");
      const data = await res.json();
      setBriefs(data);
      if (data.length > 0 && !selectedBrief) {
        handleSelectBrief(data[0].filename);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const getBriefContent = async (filename: string) => {
    const res = await fetch(`http://localhost:8000/api/briefs/${filename}`);
    const data = await res.json();
    return data.content;
  };

  const handleSelectBrief = async (filename: string) => {
    setSelectedBrief(filename);
    const content = await getBriefContent(filename);
    setBriefContent(content);
  };

  useEffect(() => {
    fetch("http://localhost:8000/api/config").then(r => r.json()).then(data => {
      setConfig(data);
      setRecipientsInput(data.recipients || "");
    }).catch(console.error);
    refreshBriefs();
  }, []);

  useEffect(() => {
    if (activeTab === "ratings") {
      fetch("http://localhost:8000/api/ratings").then(r => r.json()).then(data => {
        if (!data.error) setRatings(data);
      }).catch(console.error);
    } else if (activeTab === "runs") {
      fetch("http://localhost:8000/api/runs").then(r => r.json()).then(setRuns).catch(console.error);
    }
  }, [activeTab]);

  const saveBriefChange = async () => {
    setStatus("Saving...");
    await fetch(`http://localhost:8000/api/briefs/${selectedBrief}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content: briefContent })
    });
    setStatus("Brief saved.");
    setTimeout(() => setStatus(""), 2000);
  };

  const loadPreview = async () => {
    setStatus("Generating preview...");
    try {
      const res = await fetch("http://localhost:8000/api/newsletter/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          md_content: briefContent,
          subject: "Preview",
          recipients: [],
          gmail_user: config?.gmail_user || "test@example.com",
          gmail_password: "",
          sender_name: config?.sender_name || "AI Radar",
          base_url: config?.base_url || ""
        })
      });
      const data = await res.json();
      setPreviewHtml(data.html);
      setStatus("");
    } catch (e) {
      setStatus("Error fetching preview.");
    }
  };

  const sendNewsletter = async () => {
    setStatus("Sending...");
    try {
      const res = await fetch("http://localhost:8000/api/newsletter/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          md_content: briefContent,
          subject: `AI Radar: ${new Date().toLocaleDateString()}`,
          recipients: recipientsInput.split(",").map(e => e.trim()).filter(Boolean),
          gmail_user: config?.gmail_user,
          gmail_password: "", 
          sender_name: config?.sender_name,
          base_url: config?.base_url
        })
      });
      const data = await res.json();
      if (res.ok) {
         setStatus("🎉 Email Sent Successfully!");
      } else {
         setStatus("❌ Error: " + data.detail);
      }
    } catch (err) {
      setStatus("❌ Request failed.");
    }
    setTimeout(() => setStatus(""), 4000);
  };

  return (
    <div className="container animate-fade-in">
      <header className="header">
        <div>
          <h1 className="title-glow">🤖 AI Radar</h1>
          <p className="subtitle">Internal Intelligence Viewer</p>
        </div>
        {status && (
          <div style={{ background: "rgba(99, 102, 241, 0.2)", color: "#818cf8", padding: "8px 16px", borderRadius: "20px", fontSize: "0.875rem", fontWeight: "bold" }}>
            {status}
          </div>
        )}
      </header>

      <div className="tabs">
        {[
          { id: "viewer", label: "📄 Brief Viewer" },
          { id: "email", label: "📧 Email Composer" },
          { id: "ratings", label: "📊 Ratings" },
          { id: "runs", label: "⚙️ Pipeline Runs" }
        ].map(tab => (
          <div 
            key={tab.id} 
            className={`tab ${activeTab === tab.id ? "active" : ""}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </div>
        ))}
      </div>

      {activeTab === "viewer" && (
        <div className="glass-panel">
          <h2 style={{ marginBottom: "1rem" }}>Brief Viewer</h2>
          <select 
            className="input-glass" 
            style={{ marginBottom: "2rem" }}
            value={selectedBrief}
            onChange={(e) => handleSelectBrief(e.target.value)}
          >
            {briefs.map(b => (
              <option key={b.filename} value={b.filename}>{b.filename} ({b.modified})</option>
            ))}
          </select>
          <div style={{ background: "rgba(0,0,0,0.3)", padding: "20px", borderRadius: "10px", whiteSpace: "pre-wrap", fontFamily: "monospace", fontSize: "14px", overflowX: "auto" }}>
            {briefContent}
          </div>
        </div>
      )}

      {activeTab === "email" && (
        <div className="grid-2">
          <div className="glass-panel">
            <h2 style={{ marginBottom: "1rem" }}>🛠️ Compose Email</h2>
            <select 
              className="input-glass" 
              style={{ marginBottom: "1rem" }}
              value={selectedBrief}
              onChange={(e) => handleSelectBrief(e.target.value)}
            >
              {briefs.map(b => (
                <option key={b.filename} value={b.filename}>{b.filename} ({b.modified})</option>
              ))}
            </select>
            
            <div style={{ marginBottom: "1rem" }}>
              <label style={{ display: "block", marginBottom: "8px", fontSize: "14px", color: "#94a3b8" }}>
                Recipients (comma separated)
              </label>
              <input 
                className="input-glass" 
                value={recipientsInput}
                onChange={(e) => setRecipientsInput(e.target.value)}
                placeholder="john@example.com, jane@example.com"
              />
            </div>
            
            <textarea 
              className="input-glass"
              style={{ height: "400px", resize: "vertical", marginBottom: "1rem", fontSize: "14px", fontFamily: "monospace" }}
              value={briefContent}
              onChange={(e) => setBriefContent(e.target.value)}
            />
            
            <div style={{ display: "flex", gap: "10px" }}>
              <button className="btn-secondary" onClick={saveBriefChange}>💾 Save JSON/MD</button>
              <button className="btn-secondary" onClick={loadPreview}>👀 Preview HTML</button>
              <button className="btn-primary" style={{ flex: 1 }} onClick={sendNewsletter}>📨 Send Newsletter Now</button>
            </div>
          </div>
          
          <div className="glass-panel" style={{ padding: 0, overflow: "hidden" }}>
            <div style={{ padding: "16px 24px", borderBottom: "1px solid var(--card-border)", background: "rgba(0,0,0,0.2)"}}>
              <h3 style={{ fontSize: "1rem" }}>Preview</h3>
            </div>
            {previewHtml ? (
              <iframe 
                srcDoc={previewHtml} 
                style={{ width: "100%", height: "600px", border: "none" }}
              />
            ) : (
              <div style={{ height: "600px", display: "flex", alignItems: "center", justifyContent: "center", color: "#64748b" }}>
                Click "Preview HTML" to render email.
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === "ratings" && (
        <div className="glass-panel">
          <h2 style={{ marginBottom: "1rem" }}>📊 Newsletter Ratings</h2>
          {ratings.length === 0 ? (
            <p style={{ color: "#94a3b8" }}>No ratings available.</p>
          ) : (
            <div style={{ width: "100%", overflowX: "auto" }}>
              <table style={{ width: "100%", textAlign: "left", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ borderBottom: "1px solid var(--card-border)" }}>
                    <th style={{ padding: "12px" }}>Timestamp / Rated At</th>
                    <th style={{ padding: "12px" }}>Brief Run ID</th>
                    <th style={{ padding: "12px" }}>Score</th>
                    <th style={{ padding: "12px" }}>Label</th>
                    <th style={{ padding: "12px" }}>User</th>
                  </tr>
                </thead>
                <tbody>
                  {ratings.map((r, i) => (
                    <tr key={i} style={{ borderBottom: "1px solid var(--card-border)", background: i % 2 === 0 ? "rgba(255,255,255,0.02)" : "transparent" }}>
                      <td style={{ padding: "12px" }}>{r.timestamp || r.rated_at}</td>
                      <td style={{ padding: "12px", fontFamily: "monospace", fontSize: "12px" }}>{r.brief_id}</td>
                      <td style={{ padding: "12px", color: "var(--accent)", fontWeight: "bold" }}>{r.score} ⭐</td>
                      <td style={{ padding: "12px" }}>{r.label}</td>
                      <td style={{ padding: "12px" }}>{r.user || r.user_email || "Anonymous"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === "runs" && (
        <div className="glass-panel">
          <h2 style={{ marginBottom: "1rem" }}>⚙️ Pipeline Runs</h2>
          {runs.length === 0 ? (
            <p style={{ color: "#94a3b8" }}>No runs recorded.</p>
          ) : (
            <div style={{ width: "100%", overflowX: "auto" }}>
              <table style={{ width: "100%", textAlign: "left", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ borderBottom: "1px solid var(--card-border)" }}>
                    <th style={{ padding: "12px" }}>Run ID</th>
                    <th style={{ padding: "12px" }}>Started At</th>
                    <th style={{ padding: "12px" }}>Completed At</th>
                    <th style={{ padding: "12px" }}>Articles Fetched</th>
                    <th style={{ padding: "12px" }}>In Brief</th>
                  </tr>
                </thead>
                <tbody>
                  {runs.map((r, i) => (
                    <tr key={i} style={{ borderBottom: "1px solid var(--card-border)", background: i % 2 === 0 ? "rgba(255,255,255,0.02)" : "transparent" }}>
                      <td style={{ padding: "12px", fontFamily: "monospace", fontSize: "12px" }}>{r.run_id}</td>
                      <td style={{ padding: "12px" }}>{r.started_at}</td>
                      <td style={{ padding: "12px" }}>{r.completed_at || "In Progress"}</td>
                      <td style={{ padding: "12px" }}>{r.total_fetched}</td>
                      <td style={{ padding: "12px" }}>{r.total_in_brief}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
