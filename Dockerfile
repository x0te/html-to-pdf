# Playwright's official Python image already includes Chromium + all the
# system libs it needs (fonts, libnss3, etc.), so we don't have to fight with
# apt packages here.
FROM mcr.microsoft.com/playwright/python:v1.49.1-noble

WORKDIR /app

# Install Python deps first so the layer caches independently of source edits.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && python -m playwright install chromium

# App code
COPY converter.py app.py ./

# Hugging Face Spaces routes traffic to port 7860 by default.
ENV PORT=7860
EXPOSE 7860

# HF Spaces mounts /data writable; everything else is read-only. Render the
# output there so PDFs survive across requests within a single container.
ENV PYTHONUNBUFFERED=1

CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
