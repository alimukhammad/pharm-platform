#!/usr/bin/env python3
"""Inline the single Vite production entry, styles and local font assets for a file:// preview."""
import base64
import mimetypes
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
dist = root / "frontend" / "dist"
out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "Pharm-Platform-Hackathon-Demo.html"
index = (dist / "index.html").read_text()
if 'rel="modulepreload"' in index:
    raise RuntimeError("Offline builder does not support split chunks.")
def asset(url):
    if not url.startswith("/assets/"):
        raise ValueError(f"Unexpected asset URL: {url}")
    path = dist / url.lstrip("/")
    if not path.is_file():
        raise FileNotFoundError(path)
    return path

def css_inline(match):
    css = asset(match.group(1)).read_text()
    def embed(m):
        url = m.group(1).strip("'\042")
        if url.startswith("data:"):
            return m.group()
        p = asset(url)
        mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        return "url(data:" + mime + ";base64," + base64.b64encode(p.read_bytes()).decode() + ")"
    css = re.sub(r"url\(([^)]+)\)", embed, css)
    return "<style>" + css + "</style>"

def js_inline(match):
    js = asset(match.group(1)).read_text().replace("</script", "<\\/script")
    return '<script type="module">' + js + '</script>'

index, scripts = re.subn(r'<script type="module"[^>]*src="([^"]+)"[^>]*></script>', js_inline, index)
index, styles = re.subn(r'<link rel="stylesheet"[^>]*href="([^"]+)"[^>]*>', css_inline, index)
if scripts != 1 or styles != 1:
    raise RuntimeError("Offline builder requires one self-contained Vite entry and stylesheet.")
# Include data attribution and font licenses with the redistributed embedded assets.
notices = [(root / "frontend/src/dashboard/data/README.md").read_text()]
for package in ("@fontsource/dm-sans", "@fontsource/manrope", "react", "react-dom", "recharts", "lucide-react", "@gsap/react", "gsap"):
    folder = root / "frontend/node_modules" / package
    for name in ("LICENSE", "LICENSE.md", "LICENSE.txt"):
        candidate = folder / name
        if candidate.is_file():
            notices.append(package + "\n" + candidate.read_text())
            break
# HTML comment avoids altering the dashboard layout and preserves notices for the recipient.
index += "\n<!-- Bundled assets and notices\n" + "\n\n".join(notices).replace("--", "—") + "\n-->\n"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(index)
print(out, out.stat().st_size, "bytes")
