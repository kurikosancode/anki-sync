"""Tiny AnkiConnect JSON-RPC client."""

import json
import urllib.request
import urllib.error


class AnkiConnectClient:
    def __init__(self, url: str = "http://127.0.0.1:8765"):
        self.url = url

    def call(self, action: str, **params):
        payload = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
        req = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise ConnectionError(
                "Could not connect to AnkiConnect at http://127.0.0.1:8765. "
                "Make sure Anki is open and the AnkiConnect add-on (2055492159) is installed."
            ) from exc

        if data.get("error"):
            raise RuntimeError(f"AnkiConnect error: {data['error']}")
        return data.get("result")
