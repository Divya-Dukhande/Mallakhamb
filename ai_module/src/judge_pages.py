"""
Multi-Page HTML Templates for the Mallakhamb Judge Video Review Application.

Pages:
  1. /                               -> Upload & Start New Video Review
  2. /review/<id>                    -> Athlete Video & Highlighted Moments
  3. /review/<id>/observations       -> Movement Identification, Body & Movement Observations, Execution Cues
  4. /review/<id>/decision           -> Video Quality, Limitations & Official Judge Decision
"""

from __future__ import annotations

import html
import json
from typing import Any


BASE_CSS = """
:root {
  --bg: #f4f6f9;
  --surface: #ffffff;
  --surface-soft: #f8fafc;
  --border: #e2e8f0;
  --text: #1e293b;
  --muted: #526075;
  --navy: #14365d;
  --blue: #1d4ed8;
  --green-bg: #ecfdf5; --green-text: #065f46; --green-border: #a7f3d0;
  --amber-bg: #fffbeb; --amber-text: #92400e; --amber-border: #fde68a;
  --red-bg: #fef2f2;   --red-text: #991b1b;   --red-border: #fecaca;
  --blue-bg: #eff6ff;  --blue-text: #1e40af;  --blue-border: #bfdbfe;
  --radius: 12px;
  --shadow: 0 2px 10px rgba(15, 23, 42, 0.06);
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.5;
}
.topbar {
  background: linear-gradient(135deg, #102a43 0%, #1d4ed8 140%);
  color: #ffffff;
  padding: 16px 26px;
  box-shadow: 0 2px 12px rgba(16, 42, 67, 0.18);
}
.topbar-inner {
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.topbar h1 { margin: 0; font-size: 1.3rem; font-weight: 700; }
.topbar p { margin: 3px 0 0; font-size: 0.88rem; color: #dbeafe; }
.authority-pill {
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.28);
  padding: 7px 13px;
  border-radius: 999px;
  font-size: 0.83rem;
  font-weight: 600;
}
.step-nav-wrap {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
}
.step-nav {
  max-width: 1200px;
  margin: 0 auto;
  padding: 10px 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.step-links {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.step-link {
  text-decoration: none;
  color: var(--text);
  background: var(--surface-soft);
  border: 1px solid var(--border);
  padding: 8px 14px;
  border-radius: 9px;
  font-size: 0.9rem;
  font-weight: 600;
}
.step-link:hover { border-color: #93c5fd; background: #eff6ff; }
.step-link.active {
  background: var(--navy);
  color: #ffffff;
  border-color: var(--navy);
}
.new-btn {
  text-decoration: none;
  background: #eff6ff;
  color: var(--navy);
  border: 1px solid #bfdbfe;
  padding: 8px 14px;
  border-radius: 9px;
  font-size: 0.88rem;
  font-weight: 700;
}
.new-btn:hover { background: #dbeafe; }

.container {
  max-width: 1200px;
  margin: 22px auto 46px;
  padding: 0 20px;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 20px;
  box-shadow: var(--shadow);
  margin-bottom: 18px;
}
.card-title {
  margin: 0 0 12px;
  font-size: 1.04rem;
  font-weight: 700;
  color: var(--navy);
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}
.pill {
  display: inline-flex;
  align-items: center;
  padding: 4px 11px;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
  border: 1px solid;
}
.pill-green { background: var(--green-bg); color: var(--green-text); border-color: var(--green-border); }
.pill-blue { background: var(--blue-bg); color: var(--blue-text); border-color: var(--blue-border); }
.pill-amber { background: var(--amber-bg); color: var(--amber-text); border-color: var(--amber-border); }
.pill-red { background: var(--red-bg); color: var(--red-text); border-color: var(--red-border); }

.review-banner {
  border-radius: var(--radius);
  padding: 15px 18px;
  margin-bottom: 18px;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  border: 1px solid;
  box-shadow: var(--shadow);
}
.banner-red { background: var(--red-bg); border-color: var(--red-border); color: var(--red-text); }
.banner-amber { background: var(--amber-bg); border-color: var(--amber-border); color: var(--amber-text); }
.banner-title { font-size: 1.05rem; font-weight: 700; margin: 0 0 4px; }
.banner-reasons { margin: 0; padding-left: 18px; font-size: 0.92rem; }
.decision-badge {
  padding: 6px 12px;
  border-radius: 999px;
  font-size: 0.84rem;
  font-weight: 700;
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid rgba(0, 0, 0, 0.12);
  color: var(--text);
}

.two-col {
  display: grid;
  grid-template-columns: minmax(320px, 460px) 1fr;
  gap: 20px;
  align-items: start;
}
@media (max-width: 900px) { .two-col { grid-template-columns: 1fr; } }

.video-box {
  background: #0f172a;
  border-radius: 10px;
  overflow: hidden;
  display: flex;
  justify-content: center;
}
video { width: 100%; max-height: 520px; display: block; background: #0f172a; }
.controls-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 12px;
}
.btn-group { display: flex; flex-wrap: wrap; gap: 6px; }
.ctrl-btn {
  border: 1px solid var(--border);
  background: var(--surface-soft);
  color: var(--text);
  padding: 6px 11px;
  border-radius: 8px;
  font-size: 0.84rem;
  font-weight: 600;
  cursor: pointer;
}
.ctrl-btn:hover { background: #e2e8f0; }
.ctrl-btn.active { background: var(--navy); color: #ffffff; border-color: var(--navy); }
.time-readout {
  font-size: 0.86rem;
  font-weight: 700;
  color: var(--navy);
  background: var(--surface-soft);
  padding: 5px 10px;
  border-radius: 8px;
  border: 1px solid var(--border);
}

.timeline-track {
  position: relative;
  height: 14px;
  background: #e2e8f0;
  border-radius: 999px;
  margin: 14px 6px 6px;
}
.timeline-marker {
  position: absolute;
  top: 50%;
  transform: translate(-50%, -50%);
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2px solid #ffffff;
  cursor: pointer;
  box-shadow: 0 1px 4px rgba(0,0,0,0.25);
}

.moments-list { display: flex; flex-direction: column; gap: 9px; }
.moment-item {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 11px 13px;
  border-radius: 10px;
  border: 1px solid var(--border);
  background: var(--surface-soft);
  cursor: pointer;
  text-align: left;
  width: 100%;
}
.moment-item:hover { border-color: #93c5fd; background: #eff6ff; }
.moment-item.active { border-color: var(--navy); background: #e0f2fe; }
.ts-chip {
  background: var(--navy);
  color: #ffffff;
  font-size: 0.8rem;
  font-weight: 700;
  padding: 4px 8px;
  border-radius: 7px;
  white-space: nowrap;
}
.ind-attention .ts-chip { background: #b45309; }
.ind-positive .ts-chip { background: #047857; }
.ind-caution .ts-chip { background: #b91c1c; }

.summary-box {
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 10px;
  padding: 14px 16px;
  font-size: 0.98rem;
  color: #0c4a6e;
  font-weight: 500;
}

.obs-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}
@media (max-width: 760px) { .obs-grid { grid-template-columns: 1fr; } }
.obs-card {
  border: 1px solid var(--border);
  background: var(--surface-soft);
  border-radius: 10px;
  padding: 14px;
}
.obs-heading {
  font-size: 0.86rem;
  font-weight: 700;
  color: var(--navy);
  margin-bottom: 6px;
  text-transform: uppercase;
  letter-spacing: 0.03em;
}
.obs-text { font-size: 0.92rem; margin: 9px 0 0; }

.concern-card {
  border: 1px solid var(--border);
  border-left-width: 5px;
  border-radius: 10px;
  padding: 13px 15px;
  margin-bottom: 10px;
  background: var(--surface-soft);
}
.concern-amber { border-left-color: #f59e0b; }
.concern-red { border-left-color: #ef4444; }
.concern-blue { border-left-color: #3b82f6; }
.concern-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 4px;
}
.jump-link {
  text-decoration: none;
  border: 1px solid var(--navy);
  background: #ffffff;
  color: var(--navy);
  padding: 5px 11px;
  border-radius: 7px;
  font-size: 0.83rem;
  font-weight: 700;
}
.jump-link:hover { background: var(--navy); color: #ffffff; }

.element-name { font-size: 1.28rem; font-weight: 700; margin: 4px 0 8px; }
.meta-row { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
.meta-tag {
  background: var(--surface-soft);
  border: 1px solid var(--border);
  padding: 4px 10px;
  border-radius: 8px;
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--navy);
}
.note-list { margin: 8px 0 0; padding-left: 18px; font-size: 0.94rem; }
.note-list li { margin-bottom: 6px; }
.muted-note {
  font-size: 0.9rem;
  color: var(--muted);
  margin-top: 10px;
  background: var(--surface-soft);
  padding: 10px 13px;
  border-radius: 8px;
  border-left: 3px solid #94a3b8;
}

.page-footer-nav {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 8px;
}
.btn-primary, a.btn-primary {
  display: inline-block;
  text-decoration: none;
  background: var(--navy);
  color: #ffffff;
  border: none;
  padding: 10px 18px;
  border-radius: 9px;
  font-size: 0.93rem;
  font-weight: 700;
  cursor: pointer;
}
.btn-primary:hover, a.btn-primary:hover { background: var(--blue); }
.btn-secondary, a.btn-secondary {
  display: inline-block;
  text-decoration: none;
  background: var(--surface);
  color: var(--navy);
  border: 1px solid var(--border);
  padding: 10px 16px;
  border-radius: 9px;
  font-size: 0.92rem;
  font-weight: 700;
  cursor: pointer;
}
.btn-secondary:hover, a.btn-secondary:hover { background: #e2e8f0; }

label { display: block; font-size: 0.86rem; font-weight: 700; color: var(--navy); margin-bottom: 4px; }
select, input[type="text"], textarea {
  width: 100%;
  padding: 9px 11px;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font-family: inherit;
  font-size: 0.93rem;
  background: #ffffff;
}
textarea { min-height: 76px; resize: vertical; }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 640px) { .form-grid { grid-template-columns: 1fr; } }

.dropzone {
  border: 2px dashed #93c5fd;
  background: #f8fbff;
  border-radius: 12px;
  padding: 26px 18px;
  text-align: center;
  cursor: pointer;
  margin-bottom: 14px;
}
.dropzone.dragover { background: #e0f2fe; border-color: var(--navy); }
.history-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--surface-soft);
  margin-bottom: 9px;
}
.danger-btn {
  border: 1px solid var(--red-border);
  background: var(--red-bg);
  color: var(--red-text);
  padding: 6px 11px;
  border-radius: 8px;
  font-size: 0.83rem;
  font-weight: 700;
  cursor: pointer;
}
@media print {
  .step-nav-wrap, .page-footer-nav, .no-print { display: none !important; }
  body { background: #ffffff; }
  .card { box-shadow: none; }
}
"""


def _esc(val: Any) -> str:
    return html.escape(str(val or ""))


def _pill_class(ind: str) -> str:
    return {
        "green": "pill-green",
        "blue": "pill-blue",
        "red": "pill-red",
    }.get(ind, "pill-amber")


def _layout(title: str, body_html: str, nav_html: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(title)}</title>
  <style>{BASE_CSS}</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div>
        <h1>Mallakhamb Performance Review</h1>
        <p>Explainable Video Review Assistant for Competitive Mounts &amp; Dismounts</p>
      </div>
      <div class="authority-pill">Judge Decision-Support Only &bull; Final Authority: Human Judge</div>
    </div>
  </header>
  {nav_html}
  <main class="container">
    {body_html}
  </main>
</body>
</html>
"""


def _review_nav(review: dict[str, Any], active: str) -> str:
    rid = _esc(review["video_id"])
    return f"""
  <div class="step-nav-wrap">
    <nav class="step-nav">
      <div class="step-links">
        <a class="step-link {'active' if active == 'video' else ''}" href="/review/{rid}">1. Video &amp; Highlighted Moments</a>
        <a class="step-link {'active' if active == 'observations' else ''}" href="/review/{rid}/observations">2. Movement &amp; Body Observations</a>
        <a class="step-link {'active' if active == 'decision' else ''}" href="/review/{rid}/decision">3. Video Quality &amp; Judge Decision</a>
      </div>
      <a class="new-btn" href="/">+ Review New Video</a>
    </nav>
  </div>
"""


def _banner_html(review: dict[str, Any]) -> str:
    hr = review["human_review"]
    cls = "banner-red" if hr["indicator"] == "red" else "banner-amber"
    reasons_li = "".join(f"<li>{_esc(r)}</li>" for r in hr["reasons"])
    dec_status = hr.get("decision", {}).get("status", "Pending")
    return f"""
  <section class="review-banner {cls}">
    <div>
      <div class="banner-title">{_esc(hr['banner_title'])}</div>
      <ul class="banner-reasons">{reasons_li}</ul>
    </div>
    <div class="decision-badge">Judge Status: {_esc(dec_status)}</div>
  </section>
"""


def render_upload_page(cop_data: dict[str, Any], recent_reviews: list[dict[str, Any]]) -> str:
    """Page 1: Upload any athlete video and start dynamic analysis."""
    cop_options = {
        "rope": {
            "mount": [e["name"] for e in cop_data["apparatus"]["rope"]["mounts"]],
            "dismount": [e["name"] for e in cop_data["apparatus"]["rope"]["dismounts"]],
        },
        "pole": {
            "mount": [e["name"] for e in cop_data["apparatus"]["pole"]["mounts"]],
            "dismount": [e["name"] for e in cop_data["apparatus"]["pole"]["dismounts"]],
        },
    }

    if not recent_reviews:
        history_html = (
            '<div class="muted-note">No videos reviewed yet. Upload any Mallakhamb mount or dismount video above to get a dynamic review.</div>'
        )
    else:
        rows = []
        for r in recent_reviews:
            rid = _esc(r["video_id"])
            id_info = r["movement_identification"]
            dec_status = r["human_review"].get("decision", {}).get("status", "Pending")
            rows.append(
                f"""
                <div class="history-item" id="row-{rid}">
                  <div>
                    <div style="font-weight:700;">{_esc(r['video_filename'])}
                      <span class="meta-tag" style="margin-left:6px;">{_esc(r['apparatus'])} {_esc(r['action'])} &bull; {_esc(r['duration_label'])}</span>
                    </div>
                    <div style="font-size:0.88rem;color:var(--muted);margin-top:4px;">
                      {_esc(id_info['identified_movement'])} &bull; Created {_esc(r.get('created_at', ''))}
                    </div>
                  </div>
                  <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                    <span class="pill {_pill_class(r['human_review']['indicator'])}">{_esc(dec_status)}</span>
                    <a class="btn-primary" style="padding:7px 13px;font-size:0.85rem;" href="/review/{rid}">Open Review &rarr;</a>
                    <button class="danger-btn" onclick="deleteReview('{rid}')">Remove</button>
                  </div>
                </div>
                """
            )
        history_html = "".join(rows)

    body = f"""
  <div class="card">
    <div class="card-title"><span>Review an Athlete Video</span></div>
    <p style="margin:0 0 14px;color:var(--muted);">
      Upload any Mallakhamb mount or dismount clip from your computer. The system will examine the video and prepare a simple, timestamped review across 3 clear pages.
    </p>
    <form id="uploadForm">
      <div class="dropzone" id="dropzone">
        <input type="file" id="videoFile" accept="video/*,.mp4,.mov,.avi,.mkv,.webm" style="display:none;" />
        <div style="font-size:1.05rem;font-weight:700;color:var(--navy);" id="dropText">
          Click to choose a video file, or drag and drop it here
        </div>
        <div style="font-size:0.86rem;color:var(--muted);margin-top:5px;">
          Supports MP4, MOV, AVI, WEBM clips
        </div>
      </div>

      <div class="form-grid" style="margin-bottom:14px;">
        <div>
          <label for="apparatus">Apparatus</label>
          <select id="apparatus">
            <option value="rope">Rope Mallakhamb</option>
            <option value="pole">Pole Mallakhamb</option>
          </select>
        </div>
        <div>
          <label for="actionType">Action Type</label>
          <select id="actionType">
            <option value="auto">Let System Detect (Mount or Dismount)</option>
            <option value="mount">Mount</option>
            <option value="dismount">Dismount</option>
          </select>
        </div>
      </div>

      <div style="margin-bottom:16px;">
        <label for="declaredElement">Attempted Official Skill (Optional)</label>
        <select id="declaredElement">
          <option value="">Not sure / Let system evaluate automatically</option>
        </select>
      </div>

      <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;">
        <button type="submit" class="btn-primary" id="analyzeBtn">Analyze Video &rarr;</button>
        <span id="progressText" style="font-weight:600;color:var(--navy);"></span>
      </div>
    </form>
  </div>

  <div class="card">
    <div class="card-title"><span>Your Reviewed Videos</span></div>
    {history_html}
  </div>

  <script>
    const COP_OPTIONS = {json.dumps(cop_options)};
    const fileInput = document.getElementById("videoFile");
    const dropzone = document.getElementById("dropzone");
    const dropText = document.getElementById("dropText");
    const apparatusEl = document.getElementById("apparatus");
    const actionEl = document.getElementById("actionType");
    const elementEl = document.getElementById("declaredElement");
    let selectedFile = null;

    function refreshSkillOptions() {{
      const app = apparatusEl.value;
      const act = actionEl.value;
      let names = [];
      if (act === "auto") {{
        names = [
          ...COP_OPTIONS[app].mount.map(n => ({{ label: "Mount: " + n, value: n }})),
          ...COP_OPTIONS[app].dismount.map(n => ({{ label: "Dismount: " + n, value: n }}))
        ];
      }} else {{
        names = COP_OPTIONS[app][act].map(n => ({{ label: n, value: n }}));
      }}
      elementEl.innerHTML = '<option value="">Not sure / Let system evaluate automatically</option>' +
        names.map(item => `<option value="${{item.value.replace(/"/g, '&quot;')}}">${{item.label}}</option>`).join("");
    }}

    apparatusEl.addEventListener("change", refreshSkillOptions);
    actionEl.addEventListener("change", refreshSkillOptions);
    refreshSkillOptions();

    dropzone.addEventListener("click", () => fileInput.click());
    dropzone.addEventListener("dragover", (e) => {{ e.preventDefault(); dropzone.classList.add("dragover"); }});
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone.addEventListener("drop", (e) => {{
      e.preventDefault();
      dropzone.classList.remove("dragover");
      if (e.dataTransfer.files.length) {{
        selectedFile = e.dataTransfer.files[0];
        dropText.textContent = "Selected: " + selectedFile.name;
      }}
    }});
    fileInput.addEventListener("change", () => {{
      if (fileInput.files.length) {{
        selectedFile = fileInput.files[0];
        dropText.textContent = "Selected: " + selectedFile.name;
      }}
    }});

    document.getElementById("uploadForm").addEventListener("submit", async (e) => {{
      e.preventDefault();
      if (!selectedFile) {{
        alert("Please choose an athlete video file first.");
        return;
      }}
      const btn = document.getElementById("analyzeBtn");
      const prog = document.getElementById("progressText");
      btn.disabled = true;
      prog.textContent = "Uploading and reviewing athlete movement... Please wait.";

      try {{
        const qs = new URLSearchParams({{
          filename: selectedFile.name,
          apparatus: apparatusEl.value,
          action: actionEl.value,
          declared_element: elementEl.value
        }});
        const resp = await fetch("/api/analyze?" + qs.toString(), {{
          method: "POST",
          headers: {{ "Content-Type": "application/octet-stream" }},
          body: selectedFile
        }});
        const data = await resp.json();
        if (!resp.ok || !data.ok) {{
          throw new Error(data.error || "Analysis failed.");
        }}
        window.location.href = "/review/" + encodeURIComponent(data.review_id);
      }} catch (err) {{
        prog.textContent = "Error: " + err.message;
        btn.disabled = false;
      }}
    }});

    async function deleteReview(rid) {{
      const resp = await fetch("/api/reviews/" + encodeURIComponent(rid), {{ method: "DELETE" }});
      if (resp.ok) {{
        const el = document.getElementById("row-" + rid);
        if (el) el.remove();
      }}
    }}
  </script>
"""
    return _layout("Mallakhamb Performance Review — Upload Video", body)


def render_video_page(review: dict[str, Any]) -> str:
    """Page 2: Athlete Video, Highlighted Moments & Summary."""
    rid = _esc(review["video_id"])
    dur = max(float(review.get("duration_seconds") or 1.0), 0.5)

    markers = []
    moment_buttons = []
    for m in review["highlighted_moments"]:
        pct = max(2.0, min(98.0, (float(m["timestamp_seconds"]) / dur) * 100.0))
        color = {"positive": "#10b981", "attention": "#f59e0b", "caution": "#ef4444"}.get(m["indicator"], "#2563eb")
        end_lbl = f"–{_esc(m['end_timestamp_label'])}" if m.get("end_timestamp_label") else ""
        markers.append(
            f'<div class="timeline-marker" style="left:{pct:.1f}%;background:{color};" '
            f'title="{_esc(m["timestamp_label"])} — {_esc(m["title"])}" '
            f'onclick="jumpTo({float(m["timestamp_seconds"])})"></div>'
        )
        moment_buttons.append(
            f"""
            <button class="moment-item ind-{_esc(m['indicator'])}" data-ts="{float(m['timestamp_seconds'])}" onclick="jumpTo({float(m['timestamp_seconds'])})">
              <span class="ts-chip">{_esc(m['timestamp_label'])}{end_lbl}</span>
              <div>
                <div style="font-weight:700;font-size:0.94rem;">{_esc(m['title'])}</div>
                <div style="font-size:0.86rem;color:var(--muted);margin-top:2px;">{_esc(m['description'])}</div>
              </div>
            </button>
            """
        )

    body = f"""
  {_banner_html(review)}

  <div class="card">
    <div class="card-title">
      <span>Quick Review Summary</span>
      <span class="meta-tag">{_esc(review['video_filename'])} &bull; {_esc(review['apparatus'])} {_esc(review['action'])} &bull; {_esc(review['duration_label'])}</span>
    </div>
    <div class="summary-box">{_esc(review['review_summary'])}</div>
  </div>

  <div class="two-col">
    <div class="card">
      <div class="card-title"><span>Athlete Video</span></div>
      <div class="video-box">
        <video id="athleteVideo" controls playsinline preload="metadata" src="{_esc(review['video_url'])}"></video>
      </div>
      <div class="controls-row">
        <div class="btn-group">
          <button class="ctrl-btn" onclick="stepTime(-0.5)">-0.5s</button>
          <button class="ctrl-btn" onclick="stepTime(0.5)">+0.5s</button>
          <button class="ctrl-btn speed-btn" data-speed="0.25" onclick="setSpeed(0.25)">0.25x</button>
          <button class="ctrl-btn speed-btn" data-speed="0.5" onclick="setSpeed(0.5)">0.5x</button>
          <button class="ctrl-btn speed-btn active" data-speed="1" onclick="setSpeed(1)">1x</button>
        </div>
        <div class="time-readout" id="timeReadout">0.00s / {_esc(review['duration_label'])}</div>
      </div>
      <div style="margin-top:12px;font-size:0.83rem;font-weight:600;color:var(--muted);">
        Highlighted Moments Timeline (click any dot to jump)
      </div>
      <div class="timeline-track">{''.join(markers)}</div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>Important Highlighted Moments</span>
        <span style="font-size:0.82rem;color:var(--muted);font-weight:500;">Click to jump video</span>
      </div>
      <div class="moments-list">{''.join(moment_buttons)}</div>
    </div>
  </div>

  <div class="page-footer-nav">
    <a class="btn-secondary" href="/">&larr; Upload Another Video</a>
    <a class="btn-primary" href="/review/{rid}/observations">Next: Movement &amp; Body Observations &rarr;</a>
  </div>

  <script>
    const videoEl = document.getElementById("athleteVideo");
    const timeReadout = document.getElementById("timeReadout");

    function highlightClosest(t) {{
      document.querySelectorAll(".moment-item").forEach(el => {{
        const mt = parseFloat(el.dataset.ts);
        el.classList.toggle("active", Math.abs(mt - t) < 0.25);
      }});
    }}

    function jumpTo(seconds) {{
      if (!Number.isFinite(seconds)) return;
      const run = () => {{
        videoEl.currentTime = Math.max(0, seconds);
        videoEl.play().catch(() => {{}});
      }};
      if (videoEl.readyState >= 1) run();
      else videoEl.addEventListener("loadedmetadata", run, {{ once: true }});
      highlightClosest(seconds);
    }}

    function stepTime(delta) {{
      videoEl.pause();
      videoEl.currentTime = Math.max(0, Math.min(videoEl.duration || 999, videoEl.currentTime + delta));
    }}

    function setSpeed(rate) {{
      videoEl.playbackRate = rate;
      document.querySelectorAll(".speed-btn").forEach(b => {{
        b.classList.toggle("active", parseFloat(b.dataset.speed) === rate);
      }});
    }}

    videoEl.addEventListener("timeupdate", () => {{
      const cur = videoEl.currentTime || 0;
      const tot = Number.isFinite(videoEl.duration) ? videoEl.duration : {dur};
      timeReadout.textContent = cur.toFixed(2) + "s / " + tot.toFixed(2) + "s";
      highlightClosest(cur);
    }});

    const tParam = parseFloat(new URLSearchParams(window.location.search).get("t"));
    if (Number.isFinite(tParam)) {{
      jumpTo(tParam);
    }}
  </script>
"""
    return _layout(
        f"{review['video_filename']} — Video & Highlighted Moments",
        body,
        nav_html=_review_nav(review, "video"),
    )


def render_observations_page(review: dict[str, Any]) -> str:
    """Page 3: Identified Movement, Body & Hold Observations, and Execution Cues."""
    rid = _esc(review["video_id"])
    ident = review["movement_identification"]
    ev_list = "".join(f"<li>{_esc(e)}</li>" for e in ident["supporting_evidence"])
    prelim = (
        f'<div class="muted-note">{_esc(ident["preliminary_note"])}</div>'
        if ident.get("preliminary_note")
        else ""
    )

    obs = review["observations"]
    obs_cards = []
    for heading, item in [
        ("Body Position", obs["body_position"]),
        ("Movement & Control", obs["movement_flow"]),
        ("Possible Hold", obs["possible_hold"]),
    ]:
        obs_cards.append(
            f"""
            <div class="obs-card">
              <div class="obs-heading">{heading}</div>
              <span class="pill {_pill_class(item['indicator'])}">{_esc(item['status'])}</span>
              <p class="obs-text">{_esc(item['summary'])}</p>
            </div>
            """
        )

    concerns = review["execution_concerns"]
    if not concerns:
        concerns_html = (
            '<div class="muted-note" style="border-left-color:#10b981;background:var(--green-bg);color:var(--green-text);">'
            'No posture or alignment concerns stood out in clearly visible frames. Direct visual verification by the judge is still required.'
            '</div>'
        )
    else:
        c_blocks = []
        for c in concerns:
            c_blocks.append(
                f"""
                <div class="concern-card concern-{_esc(c['indicator'])}">
                  <div class="concern-top">
                    <span style="font-weight:700;font-size:0.97rem;">
                      {_esc(c['title'])}
                      <span class="pill {_pill_class(c['indicator'])}" style="margin-left:6px;">{_esc(c['severity'])}</span>
                    </span>
                    <a class="jump-link" href="/review/{rid}?t={float(c['timestamp_seconds'])}">Watch at {_esc(c['time_window'])} &rarr;</a>
                  </div>
                  <div style="font-size:0.92rem;">{_esc(c['description'])}</div>
                </div>
                """
            )
        concerns_html = "".join(c_blocks)

    body = f"""
  {_banner_html(review)}

  <div class="card">
    <div class="card-title">
      <span>Identified Mount / Dismount Movement</span>
      <span class="pill {_pill_class(ident['indicator'])}">{_esc(ident['status_label'])}</span>
    </div>
    <div class="element-name">{_esc(ident['identified_movement'])}</div>
    <div class="meta-row">
      <span class="meta-tag">{_esc(ident['action_type'])}</span>
      <span class="meta-tag">{_esc(ident['difficulty_display'])}</span>
      <span class="meta-tag">{_esc(ident['rulebook_reference'])}</span>
    </div>
    {prelim}
    <div style="margin-top:10px;font-weight:700;font-size:0.89rem;color:var(--navy);">Visual Evidence Observed:</div>
    <ul class="note-list">{ev_list}</ul>
    <div class="muted-note">{_esc(ident['explanation'])}</div>
  </div>

  <div class="card">
    <div class="card-title"><span>Simple Observations About Body Position, Movement &amp; Hold</span></div>
    <div class="obs-grid">{''.join(obs_cards)}</div>
  </div>

  <div class="card">
    <div class="card-title">
      <span>Visible Execution Cues to Check</span>
      <span style="font-size:0.82rem;color:var(--muted);font-weight:600;">For Judge Review Only &bull; Not Automatic Deductions</span>
    </div>
    {concerns_html}
  </div>

  <div class="page-footer-nav">
    <a class="btn-secondary" href="/review/{rid}">&larr; Back to Video &amp; Moments</a>
    <a class="btn-primary" href="/review/{rid}/decision">Next: Video Quality &amp; Judge Decision &rarr;</a>
  </div>
"""
    return _layout(
        f"{review['video_filename']} — Observations & Cues",
        body,
        nav_html=_review_nav(review, "observations"),
    )


def render_decision_page(review: dict[str, Any]) -> str:
    """Page 4: Video Quality, Limitations & Official Judge Decision."""
    rid = _esc(review["video_id"])
    q = review["video_quality_and_limitations"]
    q_notes = "".join(f"<li>{_esc(n)}</li>" for n in q["notes"])

    dec = review["human_review"].get("decision") or {}
    cur_status = dec.get("status") or "Pending"
    cur_el = dec.get("confirmed_element") or ""
    cur_comments = dec.get("comments") or ""

    options_html = "".join(
        f'<option value="{_esc(val)}" {"selected" if cur_status == val else ""}>{_esc(lbl)}</option>'
        for val, lbl in [
            ("Pending", "Pending Judge Review"),
            ("Confirmed", "Confirmed — Reviewed by Judge"),
            ("Corrected", "Corrected / Relabeled by Judge"),
            ("Panel Review", "Hold for Panel / Senior Judge Review"),
        ]
    )

    body = f"""
  {_banner_html(review)}

  <div class="card">
    <div class="card-title">
      <span>Video Quality &amp; Analysis Limitations</span>
      <span class="pill {_pill_class(q['indicator'])}">{_esc(q['video_clarity_label'])}</span>
    </div>
    <ul class="note-list">{q_notes}</ul>
  </div>

  <div class="card">
    <div class="card-title">
      <span>Official Judge Verification &amp; Final Notes</span>
      <button class="btn-secondary no-print" style="padding:6px 12px;font-size:0.84rem;" onclick="window.print()">Print Summary</button>
    </div>
    <form id="judgeForm">
      <div class="form-grid" style="margin-bottom:12px;">
        <div>
          <label for="judgeOutcome">Judge Review Status</label>
          <select id="judgeOutcome">{options_html}</select>
        </div>
        <div>
          <label for="confirmedElement">Official Skill Name (Confirm or Correct)</label>
          <input type="text" id="confirmedElement" value="{_esc(cur_el)}" placeholder="e.g., Jump & Catch, Lower Cross Back Salto" />
        </div>
      </div>
      <div style="margin-bottom:14px;">
        <label for="judgeComments">Judge Comments</label>
        <textarea id="judgeComments" placeholder="Enter your official judging remarks...">{_esc(cur_comments)}</textarea>
      </div>
      <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;" class="no-print">
        <button type="submit" class="btn-primary">Save Judge Decision</button>
        <span id="saveStatus" style="font-weight:700;color:var(--green-text);"></span>
      </div>
    </form>
  </div>

  <div class="page-footer-nav">
    <a class="btn-secondary" href="/review/{rid}/observations">&larr; Back to Observations</a>
    <a class="btn-primary" href="/">Review Another Video &rarr;</a>
  </div>

  <script>
    document.getElementById("judgeForm").addEventListener("submit", async (e) => {{
      e.preventDefault();
      const payload = {{
        video_id: "{rid}",
        status: document.getElementById("judgeOutcome").value,
        confirmed_element: document.getElementById("confirmedElement").value.trim() || null,
        comments: document.getElementById("judgeComments").value.trim() || null
      }};
      const statusEl = document.getElementById("saveStatus");
      statusEl.textContent = "Saving...";
      const resp = await fetch("/api/judge-decision", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify(payload)
      }});
      if (resp.ok) {{
        statusEl.textContent = "Saved! Judge decision updated.";
        const badge = document.querySelector(".decision-badge");
        if (badge) badge.textContent = "Judge Status: " + payload.status;
      }} else {{
        statusEl.textContent = "Could not save decision.";
      }}
    }});
  </script>
"""
    return _layout(
        f"{review['video_filename']} — Quality & Judge Decision",
        body,
        nav_html=_review_nav(review, "decision"),
    )
