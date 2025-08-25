# YouTube Downloader with Local API and GUI

## Overview
This project is a desktop YouTube video downloader that runs a local Flask server with REST API endpoints, wrapped in a Tkinter GUI for easy control.
It uses PyTubeFix to fetch the highest-resolution progressive stream (video + audio) and saves it to the user’s `Downloads/YouTube` folder.

The project is packaged into a standalone Windows `.exe` using PyInstaller, so it can run on any PC without requiring Python.  

## Features
- Runs as a single executable file, no Python installation required.
- Local Flask API on port 7860 with endpoints:
  - `GET /health` → check if the server is running.
  - `GET /download?url=<YouTubeURL>` → download a video via browser or cURL.
  - `POST /download` → JSON request to download a video.
  - `POST /api/predict/download` → Gradio-style endpoint for compatibility.
  - `GET /file=<path>` → download previously saved files.
- GUI interface:
  - Displays server running status.
  - Button to open local API in a browser.
  - Button to stop server and exit safely.
- Automatic save location in `~/Downloads/YouTube` (cross-platform).
- Prevents serving files outside the download directory.

## Tech Stack
- Python (Flask, Flask-CORS, Tkinter, PyTubeFix, Werkzeug)
- PyInstaller for packaging
- REST API + GUI hybrid design

## Usage

### Running the EXE
1. Download and run `yt-downldr.exe`.
2. The GUI will show the server status.
3. Click "Open in Browser" to open `http://127.0.0.1:7860` in your default browser.
4. Use the API endpoints or GUI to download YouTube videos.
5. Click "Stop & Exit" to safely shut down the server.

# Build Instructions
python -m venv my_env
source my_venv/Scripts/activate
pip install pyinstaller flask flask-cors pytubefix 

# Build a single-file, windowed EXE
pyinstaller --onefile --noconsole --name yt-downldr --collect-all pytubefix app2.py

# Your EXE will be at:
# dist/yt-downldr.exe

################# Steps to use extension #########################

Step 1: 
    Create a folder on your PC, for example: "extension"
    
    Inside "extension" folder, place these 3 files:
    1. manifest.json
    2. popup.html
    3. popup.js

Step 3: Enable Developer Mode in Chrome
    
    Open Google Chrome.
    
    In the address bar, type -->      "chrome://extensions/"  and press Enter.
    
    On the top-right, turn on the switch Developer mode.

Step 3: Load the extension into Chrome
    
    On the same chrome://extensions/ page, click Load unpacked.
    
    Select the folder you made in Step 1 (extension).
    
    Now you will see YouTube Downloader appear in your extensions list.

Step 4: 
    Start the backend server
    
    Find the file yt-downldr.exe that you have.
    
    Double-click it to run.


