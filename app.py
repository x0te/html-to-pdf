"""Local web UI for HTML deck -> PDF conversion.

Run:  .\.venv\Scripts\python.exe -m uvicorn app:app --reload --port 8765

Then open http://localhost:8765 in a browser.
"""

from __future__ import annotations

import pathlib
import re
import tempfile
import time
import uuid

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from converter import convert


ROOT = pathlib.Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"
OUTPUT_DIR.mkdir(exist_ok=True)


app = FastAPI(title="HTML Deck → PDF")


INDEX_HTML = r"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>HTML 발표자료 → PDF</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  :root {
    --bg: #0a0a0c;
    --panel: #131418;
    --panel-2: #1a1c22;
    --border: #232631;
    --border-strong: #2f3340;
    --fg: #f4f5f7;
    --fg-2: #c4c7cf;
    --muted: #7c8090;
    --accent: #7c9cff;
    --accent-strong: #94afff;
    --accent-fg: #0a1024;
    --ok: #6ee7a3;
    --ok-bg: #0e2218;
    --err: #ff7a7a;
    --err-bg: #2a1014;
    --shadow: 0 30px 80px rgba(0,0,0,0.55), 0 2px 6px rgba(0,0,0,0.4);
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body {
    margin: 0;
    font-family: "Inter", "Pretendard", -apple-system, "Segoe UI Variable", "Segoe UI",
                 "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
    font-size: 14px; line-height: 1.5;
    background:
      radial-gradient(900px 600px at 80% -10%, rgba(124,156,255,0.08), transparent 60%),
      radial-gradient(700px 500px at -10% 100%, rgba(124,156,255,0.05), transparent 60%),
      var(--bg);
    color: var(--fg);
    min-height: 100vh;
    display: flex; align-items: center; justify-content: center;
    padding: 40px 20px;
    -webkit-font-smoothing: antialiased;
  }
  .card {
    width: 100%; max-width: 640px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 36px 36px 28px;
    box-shadow: var(--shadow);
  }
  .head { margin-bottom: 24px; }
  h1 {
    font-size: 22px; font-weight: 600; margin: 0 0 6px;
    letter-spacing: -0.015em;
  }
  .sub { color: var(--muted); font-size: 13.5px; }

  /* Drop zone — solid border (no dashed: Chromium can mis-render dashed+radius) */
  .drop {
    position: relative;
    display: block;
    border: 1px solid var(--border-strong);
    border-radius: 14px;
    padding: 32px 24px;
    text-align: center;
    cursor: pointer;
    background: var(--panel-2);
    transition: border-color .15s, background .15s, transform .05s;
    user-select: none;
  }
  .drop:hover { border-color: #3a3f50; }
  .drop.hover { border-color: var(--accent); background: #1c2030; }
  .drop input { position: absolute; inset: 0; opacity: 0; cursor: pointer; }
  .drop .ico {
    width: 44px; height: 44px; margin: 0 auto 10px;
    display: grid; place-items: center;
    background: rgba(124,156,255,0.10);
    color: var(--accent);
    border-radius: 12px;
  }
  .drop .ico svg { width: 22px; height: 22px; display: block; }
  .drop .t { font-size: 14.5px; color: var(--fg); font-weight: 500; }
  .drop .h { font-size: 12.5px; color: var(--muted); margin-top: 4px; }

  /* Queue */
  .queue { margin-top: 18px; display: none; flex-direction: column; gap: 8px; }
  .queue.show { display: flex; }
  .row {
    display: grid;
    grid-template-columns: 22px 1fr auto;
    align-items: center; gap: 12px;
    padding: 11px 14px;
    background: var(--panel-2);
    border: 1px solid var(--border);
    border-radius: 11px;
    transition: border-color .15s, background .15s;
  }
  .row.done { border-color: #1e4633; background: #0f1d18; }
  .row.err  { border-color: #4a2128; background: #1d1115; }
  .row .name {
    font-size: 13.5px; color: var(--fg-2);
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0;
  }
  .row .meta { font-size: 11.5px; color: var(--muted); margin-top: 2px; }
  .row .col-name { min-width: 0; }
  .row .actions { display: flex; gap: 6px; align-items: center; }
  .row .a-btn {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 5px 10px; font-size: 12px;
    background: transparent;
    color: var(--accent);
    border: 1px solid var(--border-strong);
    border-radius: 7px;
    cursor: pointer; text-decoration: none;
    transition: background .12s, border-color .12s;
  }
  .row .a-btn:hover { background: rgba(124,156,255,0.08); border-color: var(--accent); }
  .row .a-btn.icon-only { padding: 5px 7px; color: var(--muted); }
  .row .a-btn.icon-only:hover { color: var(--err); border-color: #4a2128; background: rgba(255,122,122,0.06); }
  .row .a-btn svg { width: 13px; height: 13px; }

  /* Status dot */
  .dot { width: 10px; height: 10px; border-radius: 50%; background: var(--border-strong); justify-self: center; }
  .row.queued .dot { background: var(--border-strong); }
  .row.working .dot { background: var(--accent); box-shadow: 0 0 0 0 rgba(124,156,255,0.7); animation: pulse 1.4s infinite; }
  .row.done .dot { background: var(--ok); }
  .row.err .dot  { background: var(--err); }
  @keyframes pulse {
    0%   { box-shadow: 0 0 0 0 rgba(124,156,255,0.6); }
    70%  { box-shadow: 0 0 0 8px rgba(124,156,255,0); }
    100% { box-shadow: 0 0 0 0 rgba(124,156,255,0); }
  }

  /* Bottom action bar */
  .bar {
    display: flex; align-items: center; gap: 10px;
    margin-top: 18px;
  }
  .bar .grow { flex: 1; }
  button, .btn {
    appearance: none;
    padding: 11px 16px;
    font: inherit; font-weight: 600; font-size: 13.5px;
    border-radius: 10px; border: 1px solid transparent;
    cursor: pointer;
    transition: background .12s, border-color .12s, opacity .12s;
    display: inline-flex; align-items: center; gap: 6px;
    text-decoration: none;
  }
  .btn-primary {
    background: var(--accent); color: var(--accent-fg);
  }
  .btn-primary:hover:not(:disabled) { background: var(--accent-strong); }
  .btn-primary:disabled { background: #2a2f40; color: #6a6f80; cursor: not-allowed; }
  .btn-ghost {
    background: transparent; color: var(--fg-2);
    border-color: var(--border-strong);
  }
  .btn-ghost:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); }
  .btn-ghost:disabled { opacity: 0.4; cursor: not-allowed; }

  /* Banner */
  .banner {
    margin-top: 14px; padding: 10px 14px; border-radius: 9px; font-size: 12.5px;
    display: none; align-items: center; gap: 8px;
    border: 1px solid var(--border);
  }
  .banner.show { display: flex; }
  .banner.err { background: var(--err-bg); border-color: #5a2028; color: var(--err); }

  footer {
    margin-top: 22px; font-size: 11px; color: var(--muted); text-align: center;
    letter-spacing: 0.02em;
  }

  /* Spinner */
  .spin {
    width: 12px; height: 12px;
    border: 2px solid currentColor; border-top-color: transparent;
    border-radius: 50%;
    animation: spin .8s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }

  /* Subtle scrollbar */
  ::-webkit-scrollbar { width: 8px; }
  ::-webkit-scrollbar-thumb { background: #2a2f3c; border-radius: 4px; }
  ::-webkit-scrollbar-thumb:hover { background: #353b4a; }
</style>
</head>
<body>
  <div class="card">
    <div class="head">
      <h1>HTML 발표자료 → PDF</h1>
      <div class="sub">AI로 만든 슬라이드 HTML 파일을 깔끔한 PDF로 변환합니다.</div>
    </div>

    <label class="drop" id="drop">
      <input type="file" id="file" accept=".html,.htm,text/html" multiple>
      <div class="ico">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 16V4"/>
          <path d="m6 10 6-6 6 6"/>
          <path d="M20 16v2a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-2"/>
        </svg>
      </div>
      <div class="t">HTML 파일을 끌어다 놓거나 클릭해서 선택</div>
      <div class="h">.html / .htm — 여러 개 한 번에 가능</div>
    </label>

    <div class="banner" id="banner"></div>

    <div class="queue" id="queue"></div>

    <div class="bar">
      <button id="go" class="btn-primary" disabled>변환 시작</button>
      <button id="clear" class="btn-ghost" disabled>비우기</button>
      <span class="grow"></span>
      <button id="downloadAll" class="btn-ghost" disabled>모두 다운로드</button>
    </div>

    <footer>로컬에서만 동작 · localhost:8765</footer>
  </div>

<script>
  const $ = sel => document.querySelector(sel);
  const drop = $('#drop'), fileIn = $('#file');
  const queueEl = $('#queue'), banner = $('#banner');
  const goBtn = $('#go'), clearBtn = $('#clear'), dlAllBtn = $('#downloadAll');

  // Queue model: [{ id, file, name, size, state, pdfName?, slides?, error? }]
  // state ∈ 'queued' | 'working' | 'done' | 'err'
  const queue = [];
  let running = false;

  const fmtMB = b => (b / 1024 / 1024).toFixed(b > 1024*1024 ? 1 : 2) + ' MB';
  const uid = () => Math.random().toString(36).slice(2, 10);

  function showBanner(kind, msg) {
    banner.className = 'banner show ' + (kind || '');
    banner.textContent = msg;
    if (kind !== 'err') setTimeout(() => banner.classList.remove('show'), 3000);
  }
  function clearBanner() { banner.classList.remove('show'); }

  function addFiles(list) {
    clearBanner();
    let added = 0, skipped = 0;
    for (const f of list) {
      if (!/\.html?$/i.test(f.name)) { skipped++; continue; }
      if (queue.some(q => q.name === f.name && q.size === f.size && q.state !== 'done' && q.state !== 'err')) continue;
      queue.push({ id: uid(), file: f, name: f.name, size: f.size, state: 'queued' });
      added++;
    }
    if (skipped) showBanner('err', `HTML이 아닌 파일 ${skipped}개는 제외됐어요.`);
    render();
  }

  function render() {
    if (queue.length === 0) {
      queueEl.classList.remove('show');
      queueEl.innerHTML = '';
    } else {
      queueEl.classList.add('show');
      queueEl.innerHTML = queue.map(rowHtml).join('');
      // Wire remove buttons
      queueEl.querySelectorAll('[data-rm]').forEach(b => {
        b.addEventListener('click', e => {
          const id = e.currentTarget.getAttribute('data-rm');
          const i = queue.findIndex(q => q.id === id);
          if (i >= 0 && queue[i].state !== 'working') {
            queue.splice(i, 1);
            render();
          }
        });
      });
    }
    const anyQueued  = queue.some(q => q.state === 'queued');
    const anyDone    = queue.some(q => q.state === 'done');
    const anyActive  = queue.length > 0;
    goBtn.disabled    = running || !anyQueued;
    clearBtn.disabled = running || !anyActive;
    dlAllBtn.disabled = running || !anyDone;
  }

  function rowHtml(q) {
    let right = '';
    if (q.state === 'queued') {
      right = `<button class="a-btn icon-only" data-rm="${q.id}" title="제거">
                 <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18M6 6l12 12"/></svg>
               </button>`;
    } else if (q.state === 'working') {
      right = `<span class="spin" style="color:var(--accent)"></span>`;
    } else if (q.state === 'done') {
      right = `<a class="a-btn" href="/download/${encodeURIComponent(q.pdfName)}" download="${q.pdfName}">
                 <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/></svg>
                 PDF
               </a>`;
    } else if (q.state === 'err') {
      right = `<button class="a-btn icon-only" data-rm="${q.id}" title="제거">
                 <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18M6 6l12 12"/></svg>
               </button>`;
    }
    let meta = fmtMB(q.size);
    if (q.state === 'done') meta += ` · 슬라이드 ${q.slides}장 · ${q.elapsed.toFixed(1)}초`;
    if (q.state === 'err') meta += ` · ${q.error}`;
    if (q.state === 'working') meta += ` · 변환 중...`;
    return `
      <div class="row ${q.state}">
        <div class="dot"></div>
        <div class="col-name">
          <div class="name" title="${escapeHtml(q.name)}">${escapeHtml(q.name)}</div>
          <div class="meta">${escapeHtml(meta)}</div>
        </div>
        <div class="actions">${right}</div>
      </div>`;
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({
      '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;','\'':'&#39;'
    })[c]);
  }

  async function runQueue() {
    if (running) return;
    running = true; render();
    for (const item of queue) {
      if (item.state !== 'queued') continue;
      item.state = 'working'; render();
      const t0 = performance.now();
      try {
        const fd = new FormData();
        fd.append('file', item.file);
        const r = await fetch('/convert', { method: 'POST', body: fd });
        const j = await r.json();
        if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
        item.state = 'done';
        item.pdfName = j.pdf_name;
        item.slides = j.slides;
        item.elapsed = (performance.now() - t0) / 1000;
      } catch (e) {
        item.state = 'err';
        item.error = String(e.message || e);
      }
      render();
    }
    running = false; render();
  }

  drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('hover'); });
  drop.addEventListener('dragleave', () => drop.classList.remove('hover'));
  drop.addEventListener('drop', e => {
    e.preventDefault();
    drop.classList.remove('hover');
    addFiles(e.dataTransfer.files);
  });
  fileIn.addEventListener('change', e => {
    addFiles(e.target.files);
    e.target.value = '';  // allow re-selecting same file
  });

  goBtn.addEventListener('click', runQueue);
  clearBtn.addEventListener('click', () => {
    if (running) return;
    queue.length = 0; render();
  });
  // Trigger each PDF as its own download. Browsers (Chrome) ask once to allow
  // multi-file downloads from the page — after that all queued links fire.
  dlAllBtn.addEventListener('click', async () => {
    const done = queue.filter(q => q.state === 'done');
    for (const q of done) {
      const a = document.createElement('a');
      a.href = `/download/${encodeURIComponent(q.pdfName)}`;
      a.download = q.pdfName;
      document.body.appendChild(a);
      a.click();
      a.remove();
      // Small gap so the browser registers them as separate downloads.
      await new Promise(r => setTimeout(r, 150));
    }
  });
</script>
</body>
</html>
"""


def _safe_stem(name: str) -> str:
    stem = pathlib.Path(name).stem
    stem = re.sub(r"[^\w가-힣\-_. ]+", "_", stem).strip().strip(".")
    return stem or "deck"


def _safe_output_path(name: str) -> pathlib.Path:
    """Resolve `name` inside OUTPUT_DIR, refusing traversal."""
    target = (OUTPUT_DIR / name).resolve()
    out_resolved = OUTPUT_DIR.resolve()
    if target.parent != out_resolved:
        raise HTTPException(400, f"잘못된 경로: {name}")
    return target


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse(INDEX_HTML)


@app.post("/convert")
async def convert_endpoint(file: UploadFile = File(...)):
    if not file.filename or not re.search(r"\.html?$", file.filename, re.I):
        raise HTTPException(400, "HTML 파일이 아닙니다")

    data = await file.read()
    if not data:
        raise HTTPException(400, "빈 파일")

    stem = _safe_stem(file.filename)
    job_id = uuid.uuid4().hex[:8]
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix=f"htmlpdf_{job_id}_"))
    html_path = tmp_dir / f"{stem}.html"
    html_path.write_bytes(data)

    pdf_name = f"{stem}.pdf"
    pdf_path = OUTPUT_DIR / pdf_name
    if pdf_path.exists():
        pdf_name = f"{stem}_{job_id}.pdf"
        pdf_path = OUTPUT_DIR / pdf_name

    t0 = time.time()
    try:
        info = await convert(html_path, pdf_path)
    except Exception as e:
        raise HTTPException(500, f"변환 실패: {e}")
    elapsed = time.time() - t0

    try:
        html_path.unlink(missing_ok=True)
        tmp_dir.rmdir()
    except Exception:
        pass

    return JSONResponse({
        "pdf_name": pdf_name,
        "slides": info.count,
        "width": info.width,
        "height": info.height,
        "size": pdf_path.stat().st_size,
        "elapsed": elapsed,
    })


@app.get("/download/{name}")
async def download(name: str):
    target = _safe_output_path(name)
    if not target.exists():
        raise HTTPException(404, "파일 없음")
    return FileResponse(target, media_type="application/pdf", filename=name)
