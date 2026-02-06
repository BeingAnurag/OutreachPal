"use client";

import { useEffect, useMemo, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

const parseRecipientsText = (text) => {
  return text
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const parts = line.split(/,|\t/).map((p) => p.trim());
      return {
        email: parts[0] || "",
        name: parts[1] || "",
        company: parts[2] || ""
      };
    })
    .filter((r) => r.email);
};

const fetchJson = async (url, options = {}) => {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(data.detail || "Request failed");
  }
  return res.json();
};

export default function Dashboard() {
  const [mode, setMode] = useState("draft");
  const [templates, setTemplates] = useState([]);
  const [selectedTemplate, setSelectedTemplate] = useState("default");
  const [subject, setSubject] = useState("");
  const [html, setHtml] = useState("");
  const [recipientsText, setRecipientsText] = useState("");
  const [resumeInfo, setResumeInfo] = useState(null);
  const [preview, setPreview] = useState({ subject: "", html: "" });
  const [logs, setLogs] = useState([]);
  const [status, setStatus] = useState("");
  const [sheetColumns, setSheetColumns] = useState([]);
  const [sheetRows, setSheetRows] = useState([]);
  const [mapping, setMapping] = useState({ email: "", name: "", company: "" });
  const [confirmSend, setConfirmSend] = useState(false);

  useEffect(() => {
    loadTemplates();
    loadResume();
    loadLogs();
  }, []);

  const loadTemplates = async () => {
    const data = await fetchJson(`${API_BASE}/api/templates`);
    setTemplates(data);
    const defaultTemplate = data.find((t) => t.id === "default") || data[0];
    if (defaultTemplate) {
      setSelectedTemplate(defaultTemplate.id);
      setSubject(defaultTemplate.subject || "");
      setHtml(defaultTemplate.html || "");
    }
  };

  const loadTemplate = async (id) => {
    const template = await fetchJson(`${API_BASE}/api/templates/${id}`);
    setSubject(template.subject || "");
    setHtml(template.html || "");
  };

  const loadResume = async () => {
    const data = await fetchJson(`${API_BASE}/api/resume`);
    setResumeInfo(data.resume || null);
  };

  const loadLogs = async () => {
    const data = await fetchJson(`${API_BASE}/api/logs`);
    setLogs(data.lines || []);
  };

  const recipients = useMemo(() => {
    if (sheetRows.length && mapping.email) {
      return sheetRows
        .map((row) => ({
          email: row[mapping.email] || "",
          name: mapping.name ? row[mapping.name] || "" : "",
          company: mapping.company ? row[mapping.company] || "" : ""
        }))
        .filter((r) => r.email);
    }
    return parseRecipientsText(recipientsText);
  }, [recipientsText, sheetRows, mapping]);

  const handlePreview = async () => {
    setStatus("Rendering preview...");
    const data = await fetchJson(`${API_BASE}/api/preview`, {
      method: "POST",
      body: JSON.stringify({
        template_id: selectedTemplate,
        subject_override: subject,
        html_override: html,
        variables: recipients[0] || {}
      })
    });
    setPreview(data);
    setStatus("Preview updated");
  };

  const handleCreate = async () => {
    if (mode === "send" && !confirmSend) {
      setStatus("Confirm send mode before proceeding.");
      return;
    }
    setStatus("Creating emails...");
    const endpoint = mode === "send" ? "/api/emails/send" : "/api/emails/draft";
    const data = await fetchJson(`${API_BASE}${endpoint}`, {
      method: "POST",
      body: JSON.stringify({
        template_id: selectedTemplate,
        recipients,
        subject_override: subject,
        html_override: html,
        attach_resume: true,
        confirm: mode === "send" ? true : undefined
      })
    });
    setStatus(`${data.message}: ${data.created} created, ${data.duplicates} duplicates`);
    loadLogs();
  };

  const handleResumeUpload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API_BASE}/api/resume`, { method: "POST", body: form });
    const data = await res.json();
    setResumeInfo(data.resume);
    setStatus("Resume uploaded");
  };

  const handleSheetUpload = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API_BASE}/api/recipients/parse`, { method: "POST", body: form });
    const data = await res.json();
    setSheetColumns(data.columns || []);
    setSheetRows(data.rows || []);
    setMapping({ email: "", name: "", company: "" });
    setStatus("Sheet uploaded");
  };

  return (
    <main>
      <h1>OutreachPal</h1>
      <p>Draft or send outreach emails fast, with local safety defaults.</p>

      <div className="panel">
        <div className="row">
          <div>
            <label>Email mode</label>
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="draft">Draft (default)</option>
              <option value="send">Send (confirmation required)</option>
            </select>
          </div>
          <div>
            <label>Template</label>
            <select
              value={selectedTemplate}
              onChange={(e) => {
                setSelectedTemplate(e.target.value);
                loadTemplate(e.target.value);
              }}
            >
              {templates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label>Resume</label>
            <div className="inline">
              <span className="badge">{resumeInfo ? resumeInfo.original_name : "No resume"}</span>
              <input type="file" onChange={handleResumeUpload} />
            </div>
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="row">
          <div>
            <label>Subject</label>
            <input value={subject} onChange={(e) => setSubject(e.target.value)} />
          </div>
        </div>
        <div style={{ marginTop: 12 }}>
          <label>HTML Body</label>
          <textarea value={html} onChange={(e) => setHtml(e.target.value)} />
        </div>
        <div className="inline" style={{ marginTop: 12 }}>
          <button className="secondary" onClick={handlePreview}>Preview with first recipient</button>
          <span className="notice">Variables like {"{{name}}"} and {"{{company}}"} are supported.</span>
        </div>
      </div>

      <div className="panel">
        <h3>Quick Send (paste recipients)</h3>
        <label>Format: email, name, company (one per line)</label>
        <textarea
          value={recipientsText}
          onChange={(e) => setRecipientsText(e.target.value)}
          placeholder="jane@example.com, Jane, Acme"
        />
      </div>

      <div className="panel">
        <h3>Sheet Upload (optional)</h3>
        <input type="file" onChange={handleSheetUpload} />
        {sheetColumns.length > 0 && (
          <div className="row" style={{ marginTop: 12 }}>
            <div>
              <label>Email column</label>
              <select value={mapping.email} onChange={(e) => setMapping({ ...mapping, email: e.target.value })}>
                <option value="">Select</option>
                {sheetColumns.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label>Name column</label>
              <select value={mapping.name} onChange={(e) => setMapping({ ...mapping, name: e.target.value })}>
                <option value="">Optional</option>
                {sheetColumns.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
            <div>
              <label>Company column</label>
              <select value={mapping.company} onChange={(e) => setMapping({ ...mapping, company: e.target.value })}>
                <option value="">Optional</option>
                {sheetColumns.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>
        )}
      </div>

      <div className="panel split">
        <div>
          <h3>Preview</h3>
          <div className="preview">
            <strong>{preview.subject}</strong>
            <div dangerouslySetInnerHTML={{ __html: preview.html }} />
          </div>
        </div>
        <div>
          <h3>Actions</h3>
          <div className="inline" style={{ marginBottom: 12 }}>
            <span className="badge">Recipients: {recipients.length}</span>
            {mode === "send" && (
              <label className="inline">
                <input
                  type="checkbox"
                  checked={confirmSend}
                  onChange={(e) => setConfirmSend(e.target.checked)}
                />
                Confirm Send mode
              </label>
            )}
          </div>
          <button onClick={handleCreate}>Create {mode === "send" ? "Send" : "Draft"}</button>
          {status && <p className="notice">{status}</p>}
        </div>
      </div>

      <div className="panel">
        <h3>Logs</h3>
        <div className="preview">
          {logs.length === 0 && <p className="notice">No logs yet.</p>}
          {logs.map((line, index) => (
            <div key={index} className="notice">{line}</div>
          ))}
        </div>
      </div>
    </main>
  );
}
