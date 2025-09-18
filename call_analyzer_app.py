"""
Improved Call Analyzer App (UI upgraded)

This file is a Flask app that analyzes customer call transcripts using the Groq API.
It includes a modern Bootstrap-based UI, asynchronous analysis (AJAX), sample transcripts dropdown,
copy-to-clipboard buttons, and a CSV download link.

Usage:
  1) pip install -r requirements.txt  (flask, groq, python-dotenv)
  2) set GROQ_API_KEY in env or place in .env
  3) python call_analyzer_app.py
  4) Open http://127.0.0.1:5000

"""

import os
import csv
from pathlib import Path
from flask import Flask, request, render_template_string, jsonify, send_file
from groq import Groq
from dotenv import load_dotenv

# Load .env if present
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError("Please set GROQ_API_KEY environment variable before running the app.")

# Initialize Groq client
client = Groq(api_key=GROQ_API_KEY)

app = Flask(__name__)

CSV_FILE = Path("call_analysis.csv")

HTML_TEMPLATE = """
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Call Analyzer — Groq</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
      body { padding-top: 40px; background: #f8f9fa; }
      .card-result { margin-top: 18px; }
      textarea { resize: vertical; }
      .spinner-border{ width:1.2rem; height:1.2rem }
    </style>
  </head>
  <body>
    <div class="container">
      <div class="row justify-content-center">
        <div class="col-lg-8">
          <div class="card shadow-sm">
            <div class="card-body">
              <div class="d-flex justify-content-between align-items-center mb-3">
                <h3 class="card-title mb-0">Customer Call Analyzer</h3>
                <a class="btn btn-outline-secondary btn-sm" href="/download_csv" target="_blank">Download CSV</a>
              </div>

              <div class="mb-3">
                <label for="sampleSelect" class="form-label">Choose a sample</label>
                <select id="sampleSelect" class="form-select">
                  <option value="">-- Select a sample transcript --</option>
                  <option>Hi, I was trying to book a slot yesterday but the payment failed and the money was deducted from my card.</option>
                  <option>I received the wrong item and I need a replacement. The order ID is 12345 and I want a refund.</option>
                  <option>Thank you — the support agent was very helpful and resolved my issue quickly.</option>
                </select>
              </div>

              <div class="mb-3">
                <label for="transcript" class="form-label">Paste transcript</label>
                <textarea id="transcript" class="form-control" rows="8">{{ sample }}</textarea>
              </div>

              <div class="d-flex gap-2">
                <button id="analyzeBtn" class="btn btn-primary">Analyze</button>
                <button id="clearBtn" class="btn btn-outline-secondary">Clear</button>
                <div id="status" class="align-self-center text-muted ms-2" style="display:none;"><span class="spinner-border" role="status" aria-hidden="true"></span> Analyzing...</div>
              </div>

              <div id="results" class="card-result"></div>

              <hr/>
              <small class="text-muted">CSV saved at: <code id="csvPath">{{ csv_path }}</code></small>
            </div>
          </div>

          <p class="text-center text-muted mt-3">Built with Flask + Groq — paste a transcript, click Analyze, results are saved to CSV.</p>
        </div>
      </div>
    </div>

    <script>
      const analyzeBtn = document.getElementById('analyzeBtn');
      const transcriptEl = document.getElementById('transcript');
      const resultsEl = document.getElementById('results');
      const statusEl = document.getElementById('status');
      const clearBtn = document.getElementById('clearBtn');
      const sampleSelect = document.getElementById('sampleSelect');

      sampleSelect.addEventListener('change', () => {
        if(sampleSelect.value) transcriptEl.value = sampleSelect.value;
      });

      clearBtn.addEventListener('click', () => { transcriptEl.value = ''; resultsEl.innerHTML = ''; });

      analyzeBtn.addEventListener('click', async () => {
        const text = transcriptEl.value.trim();
        if(!text){ alert('Please paste a transcript first'); return; }
        // show spinner
        statusEl.style.display = 'inline-block';
        analyzeBtn.disabled = true;
        try{
          const resp = await fetch('/api/analyze', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ transcript: text })
          });
          const data = await resp.json();
          if(resp.ok){
            renderResult(data);
          } else {
            resultsEl.innerHTML = `<div class="alert alert-danger">Error: ${data.error || 'Unknown error'}</div>`;
          }
        } catch(err){
          resultsEl.innerHTML = `<div class="alert alert-danger">Network error: ${err}</div>`;
        } finally{
          statusEl.style.display = 'none';
          analyzeBtn.disabled = false;
        }
      });

      function renderResult(data){
        const summaryHtml = `<div class="card mt-3"><div class="card-body"><h5>Original Transcript</h5><pre class="bg-light p-2 rounded">${escapeHtml(data.transcript)}</pre><h5 class="mt-3">Summary</h5><p>${escapeHtml(data.summary)}</p><h5 class="mt-3">Sentiment</h5><p>${escapeHtml(data.sentiment)}</p><div class="d-flex gap-2 mt-2"><button class="btn btn-outline-primary btn-sm" onclick="copyText(${JSON.stringify(data.summary)})">Copy Summary</button><button class="btn btn-outline-secondary btn-sm" onclick="copyText(${JSON.stringify(data.sentiment)})">Copy Sentiment</button></div></div></div>`;
        resultsEl.innerHTML = summaryHtml;
      }

      function copyText(text){
        navigator.clipboard.writeText(text).then(()=>{
          alert('Copied to clipboard');
        }).catch(()=>{ alert('Copy failed'); });
      }

      function escapeHtml(unsafe) {
        return unsafe
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/\"/g, "&quot;")
          .replace(/'/g, "&#039;");
      }
    </script>
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js"></script>
  </body>
</html>
"""


def summarize_transcript(transcript: str) -> str:
    """Call Groq chat completion to produce a 2-3 sentence summary."""
    messages = [
        {"role": "system", "content": "You are a concise assistant. Summarize customer call transcripts in 2-3 sentences."},
        {"role": "user", "content": f"Summarize the following customer call transcript in 2-3 sentences:\n\n{transcript}"},
    ]
    resp = client.chat.completions.create(messages=messages, model="openai/gpt-oss-20b")
    return resp.choices[0].message.content.strip()


def classify_sentiment(transcript: str) -> str:
    """Call Groq to classify sentiment: Positive / Neutral / Negative (optionally a one-word emotion)."""
    messages = [
        {"role": "system", "content": "You are a concise assistant. Classify customer sentiment as Positive, Neutral, or Negative and optionally give a one-word emotion (e.g., frustrated). Return a short answer."},
        {"role": "user", "content": f"Classify the customer's sentiment for the transcript below. Return only a short answer like: Negative | frustrated. Transcript:\n\n{transcript}"},
    ]
    resp = client.chat.completions.create(messages=messages, model="openai/gpt-oss-20b")
    return resp.choices[0].message.content.strip()


def save_row(transcript: str, summary: str, sentiment: str, filename: Path = CSV_FILE) -> None:
    """Append a row to CSV, add header if the file doesn't exist."""
    header = ["Transcript", "Summary", "Sentiment"]
    exists = filename.exists()
    with open(filename, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not exists:
            writer.writerow(header)
        writer.writerow([transcript, summary, sentiment])


@app.route("/", methods=["GET"])
def index():
    sample = "Hi, I was trying to book a slot yesterday but the payment failed and the money was deducted from my card."
    return render_template_string(HTML_TEMPLATE, sample=sample, csv_path=str(CSV_FILE.resolve()))


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    data = request.get_json(force=True)
    transcript = data.get("transcript", "").strip()
    if not transcript:
        return jsonify({"error": "transcript required"}), 400

    try:
        summary = summarize_transcript(transcript)
        sentiment = classify_sentiment(transcript)
        save_row(transcript, summary, sentiment)
        return jsonify({"transcript": transcript, "summary": summary, "sentiment": sentiment})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/download_csv')
def download_csv():
    if not CSV_FILE.exists():
        return "CSV not found", 404
    return send_file(str(CSV_FILE.resolve()), as_attachment=True)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)