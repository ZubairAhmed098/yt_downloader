// Local backend
const BASE = "http://127.0.0.1:7860";
const API_URL = `${BASE}/api/predict/download`;

function setStatus(msg) {
  document.getElementById("status").textContent = msg;
}

// Build an absolute URL from a backend-provided relative "/file=..." path.
function toAbsolute(urlOrPath) {
  const base = BASE.replace(/\/+$/, "");
  if (!urlOrPath) return "";
  return urlOrPath.startsWith("http") ? urlOrPath
       : urlOrPath.startsWith("/")   ? `${base}${urlOrPath}`
       : `${base}/${urlOrPath}`;
}

// Try to pick a direct file URL from Gradio-like payload
function pickDownloadURL(fileInfo, payload) {
  if (fileInfo && typeof fileInfo === "object") {
    if (fileInfo.url && /^https?:\/\//i.test(fileInfo.url)) return fileInfo.url;
    if (fileInfo.path && /^https?:\/\//i.test(fileInfo.path)) return fileInfo.path;
    if (fileInfo.name && /^https?:\/\//i.test(fileInfo.name)) return fileInfo.name;
    // If we have a local path/name only, the server also returns a relative "/file=..."
    const builtFromPath = payload?.data?.[2];
    if (typeof builtFromPath === "string" && builtFromPath) {
      return toAbsolute(builtFromPath);
    }
  }
  // Some servers just return a string in data[0]
  const d0 = payload?.data?.[0];
  if (typeof d0 === "string") {
    return /^https?:\/\//i.test(d0) ? d0 : toAbsolute(d0);
  }
  // Fallback: third item (server-built path)
  const p2 = payload?.data?.[2];
  if (typeof p2 === "string" && p2) return toAbsolute(p2);

  return "";
}

document.getElementById("download").addEventListener("click", async () => {
  const url = (document.getElementById("url").value || "").trim();
  setStatus("Processing…");

  try {
    if (!url) {
      setStatus("Please enter a YouTube URL.");
      return;
    }

    const resp = await fetch(API_URL, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ data: [url] })
    });

    const ct = resp.headers.get("content-type") || "";
    if (!ct.includes("application/json")) {
      const txt = await resp.text().catch(() => "");
      console.error("Non-JSON response:", txt.slice(0, 400));
      setStatus("Error: backend did not return JSON — is the server running?");
      return;
    }

    const payload = await resp.json();
    console.log("Payload:", payload);

    const fileInfo = payload?.data?.[0] ?? null;
    const message  = payload?.data?.[1];
    if (typeof message === "string" && message) setStatus(message);

    const fileUrl = pickDownloadURL(fileInfo, payload);
    if (!fileUrl) {
      console.error("No downloadable URL derivable:", payload);
      setStatus("Error: No downloadable file URL returned.");
      return;
    }

    chrome.downloads.download({ url: fileUrl }, () => {
      if (chrome.runtime.lastError) {
        console.error("Chrome download error:", chrome.runtime.lastError);
        setStatus("Download error: " + chrome.runtime.lastError.message);
        return;
      }
      if (!message || !/Downloaded/i.test(message)) setStatus("Download started!");
    });
  } catch (err) {
    console.error("Request failed:", err);
    setStatus("Error: " + (err?.message || String(err)));
  }
});

document.getElementById("url").addEventListener("keydown", (e) => {
  if (e.key === "Enter") document.getElementById("download").click();
});

