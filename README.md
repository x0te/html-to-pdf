# HTML 발표자료 → PDF

AI가 만든 HTML 슬라이드 데크를 헤드리스 Chromium으로 정확하게 렌더링한 뒤 슬라이드 한 장당 한 페이지로 PDF를 뽑아주는 로컬 웹 도구입니다.

<p align="center">
  <img src="docs/screenshot.png" alt="UI screenshot" width="640">
</p>

<p align="center">
  <a href="https://huggingface.co/spaces/x0te/html-to-pdf">🚀 라이브 데모 (Live Demo)</a>
</p>

## 왜 만들었나

Claude 아티팩트처럼 자산을 base64로 번들링해 JavaScript로 풀어내는 HTML 데크는 단순히 브라우저 "PDF로 인쇄" 기능으로 깔끔하게 안 나옵니다. 슬라이드 하나만 보이고 나머지는 숨겨져 있거나, 폰트/이미지가 깨지거나, 페이지 크기가 안 맞아요. 이 도구는 JS가 다 풀린 상태로 모든 슬라이드를 페이지 단위로 강제 배치한 뒤 PDF를 출력합니다.

## 주요 기능

- **여러 파일 한 번에 처리** — 드래그&드롭으로 큐에 쌓고 순차적으로 변환
- **파일별 진행 상태** — 대기 / 변환 중 / 완료 / 실패
- **개별 다운로드 + 모두 다운로드** — 변환된 PDF를 각각 또는 한꺼번에 받기
- **슬라이드 크기 자동 감지** — 1600×900이든 다른 비율이든 슬라이드 픽셀 크기에 맞춘 PDF 페이지 생성
- **로컬 전용** — 파일을 외부로 보내지 않음. 모든 변환은 localhost에서 일어남

## 동작 원리

1. Playwright(Chromium 헤드리스)로 HTML을 띄워 JS가 자산을 다 풀 때까지 대기
2. `section[data-deck-slide]` 등 슬라이드 컨테이너를 자동 탐지
3. 모든 슬라이드의 `position`/`transform`을 무력화하고 페이지 크기 블록으로 강제 레이아웃
4. 슬라이드 픽셀 크기 그대로의 PDF 페이지를 출력 (`width`/`height` 동적 설정)

지원하는 슬라이드 셀렉터는 `converter.py`의 `SLIDE_SELECTORS`에서 추가/조정할 수 있습니다.

## 요구사항

- Windows / macOS / Linux
- Python 3.10 이상

## 설치

```powershell
# 1. 저장소 클론
git clone https://github.com/x0te/html-to-pdf.git
cd html-to-pdf

# 2. 가상환경 + 의존성
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Playwright Chromium 다운로드 (약 300MB)
.\.venv\Scripts\python.exe -m playwright install chromium
```

macOS / Linux는 `.\.venv\Scripts\python.exe` 대신 `./.venv/bin/python`을 쓰세요.

## 실행

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --port 8765
```

Windows에서는 `run.bat`을 더블클릭하면 서버가 뜨고 브라우저가 자동으로 열립니다.

이후 브라우저에서 http://localhost:8765 접속.

## CLI로 단발 변환

```powershell
.\.venv\Scripts\python.exe converter.py input.html output.pdf
```

## 라이선스

[MIT](LICENSE)

---

# HTML Slides → PDF (English)

A local web tool that converts AI-generated HTML slide decks into clean per-slide PDFs by rendering them in headless Chromium.

## Why

HTML decks that bundle assets as base64 and unpack them via JavaScript (e.g. Claude artifacts) don't print cleanly through the browser's "Save as PDF". Only the active slide shows, fonts break, page sizes mismatch. This tool waits for the JS to finish unpacking, force-lays-out every slide as a page-sized block, then prints a multi-page PDF at the native slide pixel size.

## Features

- **Batch processing** — drop multiple files; they're processed sequentially
- **Per-file progress** — queued / working / done / error states
- **Individual + "download all" buttons** — each PDF arrives as a separate file
- **Auto slide-size detection** — pages match the deck's native dimensions (1600×900 or otherwise)
- **Local only** — files never leave your machine

## How it works

1. Open the HTML in Playwright (headless Chromium); wait for the in-page bundler / JS to finish.
2. Auto-detect slide containers (e.g. `section[data-deck-slide]`).
3. Strip the deck runtime's `position`/`transform` and force every slide to lay out as a page-sized static block.
4. Print a PDF where the page size equals the slide's pixel dimensions.

Add new slide-container selectors in `SLIDE_SELECTORS` inside `converter.py`.

## Requirements

- Windows / macOS / Linux
- Python 3.10+

## Install

```bash
git clone https://github.com/x0te/html-to-pdf.git
cd html-to-pdf

python -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m playwright install chromium
```

## Run

```bash
./.venv/bin/python -m uvicorn app:app --port 8765
```

Then open http://localhost:8765.

On Windows, double-clicking `run.bat` starts the server and opens your browser.

## CLI usage (single file)

```bash
./.venv/bin/python converter.py input.html output.pdf
```

## License

[MIT](LICENSE)
