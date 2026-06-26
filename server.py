#!/usr/bin/env python3
"""wordcount-api — a zero-dependency word counting HTTP API."""

import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs


HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8080))
HTML_FORM = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>wordcount-api</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
           background: #f5f5f5; display: flex; justify-content: center; align-items: center;
           min-height: 100vh; padding: 1rem; }
    .card { background: #fff; border-radius: 8px; box-shadow: 0 2px 12px rgba(0,0,0,.1);
            padding: 2rem; max-width: 600px; width: 100%; }
    h1 { font-size: 1.5rem; margin-bottom: 1rem; color: #333; }
    textarea { width: 100%; min-height: 200px; padding: .75rem; border: 1px solid #ccc;
               border-radius: 4px; font-size: 1rem; font-family: inherit; resize: vertical; }
    button { margin-top: 1rem; padding: .75rem 1.5rem; background: #4f46e5; color: #fff;
             border: none; border-radius: 4px; font-size: 1rem; cursor: pointer; }
    button:hover { background: #4338ca; }
  </style>
</head>
<body>
  <div class="card">
    <h1>wordcount-api</h1>
    <form action="/count" method="post">
      <textarea name="text" placeholder="Paste your text here…"></textarea>
      <button type="submit">Count words</button>
    </form>
  </div>
</body>
</html>"""


def count_words(text: str) -> dict:
    """Return word count statistics for *text*."""
    lines = text.splitlines()
    words = len(text.split())
    chars = len(text)
    chars_no_spaces = len(text.replace(" ", "").replace("\t", "").replace("\n", "").replace("\r", ""))
    # More robust: strip all Unicode whitespace characters
    chars_no_spaces = sum(1 for c in text if not c.isspace())
    return {
        "words": words,
        "characters": chars,
        "characters_no_spaces": chars_no_spaces,
        "lines": len(lines),
    }


class WordCountHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_FORM.encode("utf-8"))
        else:
            self._json_error(404, "Not found")

    def do_POST(self):
        if self.path == "/count":
            self._handle_count()
        else:
            self._json_error(404, "Not found")

    def _handle_count(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)
        content_type = self.headers.get("Content-Type", "")

        # Parse the body depending on content type
        try:
            if "application/json" in content_type:
                data = json.loads(body)
            elif "application/x-www-form-urlencoded" in content_type:
                params = parse_qs(body.decode("utf-8", errors="replace"))
                data = {"text": params.get("text", [None])[0]}
            else:
                # Try JSON first, fallback to form
                try:
                    data = json.loads(body)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    params = parse_qs(body.decode("utf-8", errors="replace"))
                    data = {"text": params.get("text", [None])[0]}
        except Exception:
            self._json_error(400, "Invalid request body")
            return

        text = data.get("text")
        if text is None or not isinstance(text, str):
            self._json_error(400, "Missing or invalid 'text': must be a string")
            return

        result = count_words(text)
        self._json_response(200, result)

    def _json_response(self, status: int, data: dict):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def _json_error(self, status: int, message: str):
        self._json_response(status, {"error": message})

    def log_message(self, format, *args):
        # Suppress default stderr logging for cleaner test output
        return


def create_server(host: str = HOST, port: int = PORT) -> HTTPServer:
    return HTTPServer((host, port), WordCountHandler)


def main():
    server = create_server()
    print(f"Listening on {HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
