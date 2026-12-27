#!/usr/bin/env python3
"""Zero-dependency HTTP server for serving the creep_fix guide and raw files from the git repo."""

import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import pathlib
import socket
import urllib.parse
import webbrowser

ROOT_DIR = pathlib.Path(__file__).resolve().parent
ALLOWED_EXTS = {".html", ".py", ".md", ".css", ".js", ".json", ".txt"}
TEXT_UTF8_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".py": "text/plain; charset=utf-8",
  ".md": "text/markdown; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".txt": "text/plain; charset=utf-8",
}


class CreepFixHandler(SimpleHTTPRequestHandler):
  """Serve only safe static repo assets with UTF-8 content types (no dotfiles or dir listing)."""

  def _resolve_safe_path(self) -> pathlib.Path | None:
    parsed = urllib.parse.urlsplit(self.path)
    rel = urllib.parse.unquote(parsed.path)
    if rel == "/":
      rel = "/index.html"
    parts = [p for p in rel.split("/") if p]
    if any(p.startswith(".") or p == "__pycache__" for p in parts):
      return None
    target = (ROOT_DIR / "/".join(parts)).resolve()
    try:
      target.relative_to(ROOT_DIR)
    except ValueError:
      return None
    if not target.is_file() or target.suffix.lower() not in ALLOWED_EXTS:
      return None
    return target

  def guess_type(self, path):
    suffix = pathlib.Path(path).suffix.lower()
    return TEXT_UTF8_TYPES.get(suffix, super().guess_type(path))

  def do_GET(self):
    target = self._resolve_safe_path()
    if target is None:
      self.send_error(404, "Not Found")
      return
    super().do_GET()

  def do_HEAD(self):
    target = self._resolve_safe_path()
    if target is None:
      self.send_error(404, "Not Found")
      return
    super().do_HEAD()

  def end_headers(self):
    self.send_header("Cache-Control", "no-store")
    super().end_headers()


def _detect_lan_ip() -> str | None:
  try:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
      s.connect(("8.8.8.8", 80))
      return s.getsockname()[0]
  except OSError:
    return None


def main() -> None:
  parser = argparse.ArgumentParser(description="Serve op_can_creepfix copy page from this git repository")
  parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
  parser.add_argument("--port", type=int, default=8000, help="Listen port (default: 8000)")
  parser.add_argument("--open", action="store_true", help="Open browser automatically")
  args = parser.parse_args()

  handler = functools.partial(CreepFixHandler, directory=str(ROOT_DIR))
  server = ThreadingHTTPServer((args.host, args.port), handler)
  local_url = f"http://127.0.0.1:{args.port}/"
  print(f"Serving {ROOT_DIR}")
  print(f"  Local : {local_url}")
  if args.host == "0.0.0.0":
    lan_ip = _detect_lan_ip()
    if lan_ip and lan_ip != "127.0.0.1":
      print(f"  LAN   : http://{lan_ip}:{args.port}/")
  print("Press Ctrl+C to stop.")

  if args.open:
    webbrowser.open(local_url)

  try:
    server.serve_forever()
  except KeyboardInterrupt:
    print("\nStopped.")
  finally:
    server.server_close()


if __name__ == "__main__":
  main()
