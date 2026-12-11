import os
import time
from flask import Flask, jsonify, request
import requests

app = Flask(__name__)

TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "").strip()
TG_CHAT_ID = os.getenv("TG_CHAT_ID", "").strip()
RELAY_SECRET = os.getenv("RELAY_SECRET", "").strip()


def send_with_retry(text: str, attempts: int = 4) -> tuple[bool, str]:
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    last_err = "unknown error"

    for attempt in range(1, attempts + 1):
        try:
            resp = requests.post(
                url,
                json={
                    "chat_id": TG_CHAT_ID,
                    "text": text,
                    "disable_web_page_preview": True,
                },
                timeout=10,
            )
            if resp.ok:
                return True, f"sent on attempt {attempt}"
            last_err = f"Telegram HTTP {resp.status_code}: {resp.text}"
            if 400 <= resp.status_code < 500 and resp.status_code != 429:
                break
        except requests.RequestException as exc:
            last_err = f"network error: {exc}"

        if attempt < attempts:
            time.sleep(min(2 ** (attempt - 1), 8))

    return False, last_err


@app.get("/health")
def health():
    return jsonify({"status": "ok"}), 200


@app.post("/send")
def send():
    if not TG_BOT_TOKEN or not TG_CHAT_ID or not RELAY_SECRET:
        return jsonify({"ok": False, "error": "server is not configured"}), 500

    if request.headers.get("X-Relay-Secret", "") != RELAY_SECRET:
        return jsonify({"ok": False, "error": "forbidden"}), 403

    data = request.get_json(silent=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"ok": False, "error": "empty text"}), 400

    ok, info = send_with_retry(text)
    if ok:
        return jsonify({"ok": True, "info": info}), 200
    return jsonify({"ok": False, "error": info}), 502


if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
