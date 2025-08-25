import os
import tempfile
import traceback
from urllib.parse import quote
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox

from flask import Flask, request, jsonify, send_file, abort
from flask_cors import CORS

from pytubefix import YouTube
# DO NOT import pytubefix.cli.on_progress in server mode (it writes Unicode to stdout)

# ---- Flask app ----
app = Flask(__name__)
CORS(app)

# Where to store downloads
#DOWNLOAD_DIR = os.path.expanduser(r"C:\Users\findz\Downloads\YouTube")
DOWNLOAD_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "YouTube")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# --- No-op progress callback (prevents Unicode progress bar writes to stdout) ---
def _silent_progress(*_args, **_kwargs):
    pass

def download_core(url: str):
    """Download highest progressive stream; return (filepath, title)."""
    yt = YouTube(url, on_progress_callback=_silent_progress)
    # Highest progressive (video+audio)
    stream = yt.streams.get_highest_resolution()
    if stream is None or not getattr(stream, "is_progressive", False):
        stream = (
            yt.streams.filter(progressive=True, file_extension="mp4")
            .order_by("resolution").desc().first()
        )
    if stream is None:
        raise RuntimeError("No progressive stream available for this video.")
    filepath = stream.download(output_path=DOWNLOAD_DIR)
    title = yt.title or os.path.basename(filepath)
    return os.path.abspath(filepath), title

def make_public_url(abs_path: str) -> str:
    base = request.host_url.rstrip("/")
    return f"{base}/file={quote(abs_path)}"

@app.get("/")
def root():
    return "OK. POST /download {'url': ...} or POST /api/predict/download {'data':[url]}. You can also GET /download?url=..."

@app.get("/health")
def health():
    return jsonify({"ok": True})

@app.post("/debug_echo")
def debug_echo():
    return jsonify({
        "headers": dict(request.headers),
        "json": request.get_json(silent=True),
        "args": request.args.to_dict(),
        "form": request.form.to_dict(),
    })

# -------- Plain JSON ----------
@app.post("/download")
def download_plain():
    try:
        data = request.get_json(silent=True) or {}
        url = (data.get("url") or "").strip()
        if not url:
            return jsonify({"error": "No URL provided"}), 400

        filepath, title = download_core(url)
        return jsonify({
            "title": title,
            "file": filepath,
            "public_url": make_public_url(filepath),
            "status": "Downloaded successfully"
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500

# Handy quick test in browser
@app.get("/download")
def download_plain_get():
    try:
        url = (request.args.get("url") or "").strip()
        if not url:
            return jsonify({"error": "No URL provided"}), 400
        filepath, title = download_core(url)
        return jsonify({
            "title": title,
            "file": filepath,
            "public_url": make_public_url(filepath),
            "status": "Downloaded successfully (GET)"
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"{type(e).__name__}: {e}"}), 500

# -------- Gradio-style (what your popup calls) ----------
@app.post("/api/predict/download")
def download_gradio_compatible():
    """
    Accepts:
      {"data": ["<youtube-url>"]}  or  {"url": "<youtube-url>"}
    Returns:
      {"data": [ {name, path, url}, "Status", "/file=<encoded-abs-path>" ]}
    """
    try:
        payload = request.get_json(silent=True) or {}
        url = None
        if isinstance(payload.get("data"), list) and payload["data"]:
            url = payload["data"][0]
        if not url and "url" in payload:
            url = payload["url"]
        url = (url or "").strip()
        if not url:
            return jsonify({"error": "Bad payload. Expected {data:[<url>]} or {url:<url>}.", "data": []}), 400

        filepath, title = download_core(url)
        file_info = {
            "name": os.path.basename(filepath),
            "path": filepath,                 # absolute local path
            "url": make_public_url(filepath)  # direct downloadable URL
        }
        return jsonify({
            "data": [
                file_info,
                f"Downloaded '{title}' successfully!",
                f"/file={quote(filepath)}"
            ]
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "error": f"{type(e).__name__}: {e}",
            "data": [None, f"Error: {type(e).__name__}: {e}"]
        }), 500

# Serve files via: GET /file=/abs/path/to/file.mp4
@app.get("/file=<path:abs_path>")
def serve_file(abs_path):
    # Normalize and ensure it stays inside DOWNLOAD_DIR
    abs_path = os.path.abspath("/" + abs_path if not abs_path.startswith("/") else abs_path)
    if not abs_path.startswith(DOWNLOAD_DIR):
        abort(403)
    if not os.path.exists(abs_path):
        abort(404)
    return send_file(abs_path, as_attachment=True)

# ---- GUI + controllable server (start/stop) ----
# We use werkzeug's make_server so we can cleanly shut it down.
from werkzeug.serving import make_server

class ControllableFlaskServer:
    def __init__(self, flask_app, host="0.0.0.0", port=7860):
        self.flask_app = flask_app
        self.host = host
        self.port = port
        self._server = make_server(self.host, self.port, self.flask_app)
        self._ctx = self.flask_app.app_context()
        self._ctx.push()
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        try:
            self._server.shutdown()  # clean shutdown
        except Exception:
            pass

def run_gui():
    HOST = "0.0.0.0"
    PORT = 7860
    local_url = f"http://127.0.0.1:{PORT}/"
    health_url = f"http://127.0.0.1:{PORT}/health"

    server = ControllableFlaskServer(app, host=HOST, port=PORT)
    server.start()

    # --- Tkinter window ---
    root = tk.Tk()
    root.title("YouTube Downloader Server")
    root.geometry("420x200")
    root.resizable(False, False)

    style = ttk.Style()
    try:
        style.theme_use("clam")
    except Exception:
        pass

    status_var = tk.StringVar(value="Starting server...")
    indicator = tk.Canvas(root, width=14, height=14, highlightthickness=0)
    dot = indicator.create_oval(2, 2, 12, 12, fill="#FFA500", outline="")

    def set_status(color, text):
        indicator.itemconfig(dot, fill=color)
        status_var.set(text)

    def open_browser():
        webbrowser.open(local_url)

    def on_close():
        if messagebox.askokcancel("Exit", "Stop server and exit?"):
            set_status("#FF3B30", "Stopping...")
            server.stop()
            root.after(200, root.destroy)

    # Widgets
    ttk.Label(root, text="Local API URL:").pack(pady=(16, 0))
    url_frame = ttk.Frame(root)
    url_frame.pack(pady=4)
    ttk.Entry(url_frame, width=45)
    url_lbl = ttk.Label(url_frame, text=local_url, foreground="#0078D7", cursor="hand2")
    url_lbl.pack()
    url_lbl.bind("<Button-1>", lambda e: open_browser())

    status_frame = ttk.Frame(root)
    status_frame.pack(pady=(10, 2))
    indicator.pack(in_=status_frame, side="left", padx=(0, 8))
    ttk.Label(status_frame, textvariable=status_var).pack(side="left")

    btn_frame = ttk.Frame(root)
    btn_frame.pack(pady=14)
    ttk.Button(btn_frame, text="Open in Browser", command=open_browser).grid(row=0, column=0, padx=6)
    ttk.Button(btn_frame, text="Stop & Exit", command=on_close).grid(row=0, column=1, padx=6)

    # After a short delay, mark as running
    def mark_running():
        set_status("#34C759", f"Running on http://127.0.0.1:{PORT}")
    root.after(400, mark_running)

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()

if __name__ == "__main__":
    # Launch the GUI which starts/stops the Flask server
    run_gui()

