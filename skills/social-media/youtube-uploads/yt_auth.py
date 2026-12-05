#!/usr/bin/env python3
"""ขอสิทธิ์ YouTube ของช่อง CivicSpace ครั้งเดียว แล้วเก็บ refresh token ไว้ใน .env ของ Hermes

    python yt_auth.py [--client-file ~/.hermes/youtube_client_secret.json]

ขั้นตอน: สคริปต์เปิดพอร์ตบน 127.0.0.1 แล้วพิมพ์ลิงก์ล็อกอินของ Google ออกมา
เจ้าของช่องเปิดลิงก์ ล็อกอินด้วยบัญชีของช่อง กดอนุญาต Google จะเด้งกลับมาที่พอร์ตนี้พร้อมรหัส
สคริปต์แลกรหัสเป็น refresh token (PKCE) แล้วเขียนลง .env:
    YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN
จากนั้นเช็คว่าได้ช่องที่ถูกต้องด้วย channels.list(mine=true)

ไม่พิมพ์ token หรือ secret ออกหน้าจอ ใช้แค่ stdlib
"""

import argparse
import base64
import hashlib
import http.server
import json
import os
import secrets
import socketserver
import sys
import urllib.parse
import urllib.request
from pathlib import Path

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube"


def hermes_home():
    return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")


def set_env(path, values):
    """แทนค่าเดิมในไฟล์ .env หรือเติมท้ายไฟล์ ไม่แตะบรรทัดอื่น"""
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    seen = set()
    out = []
    for line in lines:
        key = line.split("=", 1)[0]
        if key in values:
            out.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            out.append(line)
    out += [f"{k}={v}" for k, v in values.items() if k not in seen]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    path.chmod(0o600)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client-file", default=str(hermes_home() / "youtube_client_secret.json"))
    a = ap.parse_args()

    client = json.loads(Path(a.client_file).expanduser().read_text())["installed"]
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if "code" not in q and "error" not in q:
                self.send_response(404)
                self.end_headers()
                return
            result.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            msg = "ได้รับสิทธิ์แล้ว ปิดหน้านี้ได้เลย" if "code" in q else "ไม่ได้รับสิทธิ์: " + q["error"][0]
            self.wfile.write(f"<h2 style='font-family:sans-serif'>{msg}</h2>".encode())

        def log_message(self, *args):
            pass

    with socketserver.TCPServer(("127.0.0.1", 0), Handler) as srv:
        redirect = f"http://127.0.0.1:{srv.server_address[1]}"
        url = AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code",
            "scope": SCOPES, "access_type": "offline", "prompt": "consent", "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256",
        })
        print("เปิดลิงก์นี้ ล็อกอินด้วยบัญชีเจ้าของช่อง แล้วกดอนุญาต:\n\n" + url + "\n", flush=True)
        while "code" not in result and "error" not in result:
            srv.handle_request()

    if "error" in result:
        sys.exit("ไม่ได้รับสิทธิ์: " + result["error"])
    if result.get("state") != state:
        sys.exit("state ไม่ตรง — ยกเลิกเพื่อความปลอดภัย")

    data = urllib.parse.urlencode({
        "code": result["code"], "client_id": client["client_id"], "client_secret": client["client_secret"],
        "redirect_uri": redirect, "grant_type": "authorization_code", "code_verifier": verifier,
    }).encode()
    tok = json.load(urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=data), timeout=30))
    if "refresh_token" not in tok:
        sys.exit("Google ไม่ส่ง refresh token มา — ลองรันใหม่")

    env_file = hermes_home() / ".env"
    set_env(env_file, {"YOUTUBE_CLIENT_ID": client["client_id"],
                       "YOUTUBE_CLIENT_SECRET": client["client_secret"],
                       "YOUTUBE_REFRESH_TOKEN": tok["refresh_token"]})

    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true",
                                 headers={"Authorization": "Bearer " + tok["access_token"]})
    ch = json.load(urllib.request.urlopen(req, timeout=30)).get("items", [])
    print(f"✓ เก็บ token ใน {env_file} แล้ว (scope: {tok.get('scope')})")
    for c in ch:
        print(f"  ช่อง: {c['snippet']['title']}  {c['snippet'].get('customUrl', '')}  id={c['id']}  "
              f"วิดีโอ {c['statistics'].get('videoCount')}  ผู้ติดตาม {c['statistics'].get('subscriberCount')}")
    if not ch:
        print("  ⚠️ บัญชีนี้ไม่มีช่อง YouTube — ล็อกอินผิดบัญชีหรือไม่ได้เลือกช่อง")


if __name__ == "__main__":
    main()
