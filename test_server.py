#!/usr/bin/env python3
"""Integration tests for wordcount-api.

Starts the server in a subprocess, runs HTTP requests against it.
No external dependencies — uses only Python stdlib (http.client, json, etc.).
"""

import json
import http.client
import os
import signal
import subprocess
import sys
import time
import unittest

HOST = "127.0.0.1"
PORT = 18080  # distinct from default 8080 to avoid collisions
BASE_URL = f"http://{HOST}:{PORT}"
SERVER_SCRIPT = os.path.join(os.path.dirname(__file__), "server.py")


class TestWordCountAPI(unittest.TestCase):
    """End-to-end tests that exercise the server as a real HTTP client."""

    @classmethod
    def setUpClass(cls):
        env = os.environ.copy()
        env["PORT"] = str(PORT)
        cls._proc = subprocess.Popen(
            [sys.executable, SERVER_SCRIPT],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
        # Wait for server to start
        cls._wait_for_server(10)

    @classmethod
    def _wait_for_server(cls, timeout: int):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                conn = http.client.HTTPConnection(HOST, PORT, timeout=2)
                conn.request("GET", "/")
                conn.getresponse()
                conn.close()
                return
            except (ConnectionRefusedError, OSError):
                time.sleep(0.2)
        raise RuntimeError(f"Server did not start within {timeout}s")

    @classmethod
    def tearDownClass(cls):
        if cls._proc:
            cls._proc.terminate()
            try:
                cls._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls._proc.kill()
                cls._proc.wait()

    def _get(self, path: str):
        conn = http.client.HTTPConnection(HOST, PORT, timeout=5)
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        return resp.status, resp.getheader("Content-Type", ""), body

    def _post_json(self, path: str, body: dict):
        data = json.dumps(body).encode("utf-8")
        conn = http.client.HTTPConnection(HOST, PORT, timeout=5)
        conn.request("POST", path, body=data, headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        return resp.status, resp.getheader("Content-Type", ""), body

    def _post_form(self, path: str, text: str):
        """POST as application/x-www-form-urlencoded (like the HTML form does)."""
        data = f"text={text}".encode("utf-8")
        conn = http.client.HTTPConnection(HOST, PORT, timeout=5)
        conn.request("POST", path, body=data,
                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        return resp.status, resp.getheader("Content-Type", ""), body

    # ---- Tests ----

    def test_get_root_returns_html(self):
        """GET / returns 200 with text/html."""
        status, ctype, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        html = body.decode("utf-8")
        self.assertIn("<textarea", html)
        self.assertIn("</form>", html)
        self.assertIn("wordcount-api", html)

    def test_post_count_basic(self):
        """POST /count with simple text returns correct counts."""
        status, ctype, body = self._post_json("/count", {"text": "hello world"})
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        data = json.loads(body)
        self.assertEqual(data["words"], 2)
        self.assertEqual(data["characters"], 11)
        self.assertEqual(data["characters_no_spaces"], 10)
        self.assertEqual(data["lines"], 1)

    def test_post_count_multiline(self):
        """POST /count with multiple lines."""
        status, _, body = self._post_json("/count", {"text": "line one\nline two\nline three"})
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["words"], 6)
        self.assertEqual(data["characters"], 28)
        self.assertEqual(data["characters_no_spaces"], 23)
        self.assertEqual(data["lines"], 3)

    def test_post_count_empty(self):
        """POST /count with empty string."""
        status, _, body = self._post_json("/count", {"text": ""})
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["words"], 0)
        self.assertEqual(data["characters"], 0)
        self.assertEqual(data["characters_no_spaces"], 0)
        self.assertEqual(data["lines"], 0)  # empty string has 0 lines

    def test_post_count_only_spaces(self):
        """POST /count with only whitespace."""
        status, _, body = self._post_json("/count", {"text": "   \n  \t  "})
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["words"], 0)
        self.assertEqual(data["characters"], 9)
        self.assertEqual(data["characters_no_spaces"], 0)
        self.assertEqual(data["lines"], 2)

    def test_post_count_missing_text(self):
        """POST /count with missing 'text' key returns 400."""
        status, _, body = self._post_json("/count", {"wrong": "data"})
        self.assertEqual(status, 400)
        data = json.loads(body)
        self.assertIn("error", data)
        self.assertIn("Missing", data["error"])

    def test_post_count_null_text(self):
        """POST /count with null text returns 400."""
        status, _, body = self._post_json("/count", {"text": None})
        self.assertEqual(status, 400)
        data = json.loads(body)
        self.assertIn("error", data)

    def test_post_count_non_string(self):
        """POST /count with non-string text (int) returns 400."""
        status, _, body = self._post_json("/count", {"text": 42})
        self.assertEqual(status, 400)
        data = json.loads(body)
        self.assertIn("error", data)

    def test_post_count_form_encoded(self):
        """POST /count as form-urlencoded (HTML form submission) works."""
        status, _, body = self._post_form("/count", "hello form world")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["words"], 3)
        self.assertEqual(data["characters"], 16)
        self.assertEqual(data["characters_no_spaces"], 14)
        self.assertEqual(data["lines"], 1)

    def test_get_404(self):
        """GET /nonexistent returns 404 JSON."""
        status, _, body = self._get("/nonexistent")
        self.assertEqual(status, 404)
        data = json.loads(body)
        self.assertIn("error", data)

    def test_post_404(self):
        """POST /nonexistent returns 404 JSON."""
        status, _, body = self._post_json("/nonexistent", {"text": "hi"})
        self.assertEqual(status, 404)
        data = json.loads(body)
        self.assertIn("error", data)

    def test_post_count_special_chars(self):
        """POST /count with special/Unicode characters."""
        status, _, body = self._post_json("/count", {"text": "héllo wörld 🌍"})
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["words"], 3)
        self.assertEqual(data["lines"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
