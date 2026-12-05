#!/usr/bin/env python3
"""ลงวิดีโอจากเพจ Facebook CivicSpace ไปยังช่อง YouTube "civic space" (@illutionstate)

    python yt_upload.py --plan [N]        ดูว่า N คลิปถัดไปจะได้ชื่อ/คำอธิบาย/เพลย์ลิสต์อะไร (ไม่แตะ YouTube)
    python yt_upload.py --upload N        อัปโหลด N คลิปถัดไป: คลิปใหม่ 3 วันล่าสุดก่อน แล้วไล่คลิปเก่าจากเก่าไปใหม่
    python yt_upload.py --status          ลงไปแล้วกี่คลิป เหลือกี่คลิป
    python yt_upload.py --upload 5 --fresh-only  ลงเฉพาะคลิปที่เพจเพิ่งโพสต์ (ใช้กับคำสั่งลงงานใหม่)
    python yt_upload.py --match-existing  จับคู่คลิปที่มีบนช่องอยู่แล้ว (คนอัปเอง) แล้วจดไว้กันลงซ้ำ

คลิปทั้งหมดของเพจ (รวมคลิปใหม่ในอนาคต) คือคิว ไม่ต้องทำรายการเอง
ที่ลงแล้วจดใน $HERMES_HOME/youtube_uploaded.json {fb_video_id: {...}} — รันซ้ำได้ ไม่ลงซ้ำ

ชื่อคลิป: title ของวิดีโอบนเพจ ถ้าไม่มีใช้บรรทัดแรกของข้อความ (ตัดแฮชแท็ก, ไม่เกิน 100 ตัว)
         ไม่มีข้อความเลยใช้ "CivicSpace · <วันที่>"
คำอธิบาย: ข้อความเต็มจากเพจ + ลิงก์เพจ · คลิปแนวตั้ง/จัตุรัสยาว ≤ 3 นาที เติม #Shorts
เพลย์ลิสต์: เดาประเด็นจากคำสำคัญ (ชุดเดียวกับหมวดบนเว็บ civicblogs) สร้างเพลย์ลิสต์ให้ถ้ายังไม่มี

credential: FACEBOOK_SYSTEM_TOKEN (อ่านวิดีโอเพจ) และ YOUTUBE_CLIENT_ID / _SECRET / _REFRESH_TOKEN
(ได้จาก yt_auth.py) จาก env หรือ .env ของ Hermes · ใช้แค่ stdlib
"""

import argparse
import difflib
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

GRAPH = "https://graph.facebook.com/v21.0/"
YT = "https://www.googleapis.com/youtube/v3/"
PAGE_ID = "728353493701593"
PAGE_URL = "https://www.facebook.com/61579556311842"
FRESH_DAYS = 3            # คลิปที่เพิ่งโพสต์ไม่เกินกี่วันได้ลงก่อนคิวคลิปเก่า
SHORTS_MAX = 180            # วินาที — YouTube ถือคลิปแนวตั้ง ≤ 3 นาทีเป็น Shorts
CATEGORY_ID = "29"          # Nonprofits & Activism
FOOTER = "CivicSpace : พื้นที่พลเมืองร่วมหาทางออกปัญหาแอลกอฮอล์"
THAI_MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]

# ประเด็น -> (ชื่อเพลย์ลิสต์, คำสำคัญ) — คำสำคัญชุดเดียวกับ CATEGORY_KEYWORDS ของ civicblogs
# เพลย์ลิสต์งานศพกับลอยกระทงใช้ของที่ทีมสร้างไว้บนช่องแล้ว
TOPICS = [
    ("งานศพงานเศร้าไม่มีน้ำเมามีแต่น้ำใจ", ["งานศพ", "ฌาปน", "เผาศพ", "ศพ"]),
    ("CivicSpace · ลอยกระทง 2569", ["ลอยกระทง", "กระทง", "ไหลประทีป"]),
    ("CivicSpace · กระทงสาย ตาก", ["กระทงสาย", "จังหวัดตาก", "เมืองตาก"]),
    ("CivicSpace · เผาเทียนเล่นไฟ สุโขทัย", ["สุโขทัย", "เผาเทียน"]),
    ("CivicSpace · ยี่เป็งเชียงใหม่", ["ยี่เป็ง", "เชียงใหม่"]),
    ("CivicSpace · เยาวชนสุขเกินร้อย ร้อยเอ็ด", ["ร้อยเอ็ด", "สุขเกินร้อย", "พนัน"]),
    ("CivicSpace · เด็กน่านโตที่นี่ได้ไหม", ["น่าน"]),
    ("CivicSpace · เดือนสิบเมืองคอน", ["เดือนสิบ", "นครศรี", "เมืองคอน"]),
    ("CivicSpace · บวชสร้างสุข อ่างทอง", ["บวช", "อ่างทอง"]),
    ("CivicSpace · งานช้างสุรินทร์", ["ช้าง", "สุรินทร์"]),
    ("CivicSpace · สงกรานต์ปลอดภัย", ["สงกรานต์", "ปี๋ใหม่เมือง", "ด่านชุมชน", "เมาไม่ขับ", "7 วันอันตราย"]),
    ("CivicSpace · Sober", ["sober", "Sober", "SOBER", "ไม่ดื่ม"]),
]

ENV_FILES = [
    os.environ.get("HERMES_HOME", "") and Path(os.environ["HERMES_HOME"]) / ".env",
    Path.home() / ".hermes" / ".env",
    Path("/opt/data/.env"),
    Path.cwd() / ".env",
    Path(__file__).resolve().parents[3] / ".env",   # repo root ของ Hermes (เครื่อง dev)
]


def hermes_home():
    return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")


STATE = hermes_home() / "youtube_uploaded.json"


def env(key):
    if os.environ.get(key):
        return os.environ[key]
    for f in ENV_FILES:
        if f and Path(f).is_file():
            for line in Path(f).read_text(encoding="utf-8").splitlines():
                if line.startswith(key + "="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def http_json(req, timeout=60):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            err = json.loads(body)["error"]
            body = err.get("message", body) if isinstance(err, dict) else err
        except Exception:
            pass
        raise SystemExit(f"HTTP {e.code} on {req.full_url.split('?')[0]}: {body}")


# ---------- Facebook ----------

def page_videos():
    """วิดีโอทั้งหมดของเพจ เรียงจากเก่าไปใหม่"""
    sys_token = env("FACEBOOK_SYSTEM_TOKEN")
    if not sys_token:
        raise SystemExit("ไม่พบ FACEBOOK_SYSTEM_TOKEN")
    page_token = http_json(urllib.request.Request(
        GRAPH + PAGE_ID + "?" + urllib.parse.urlencode({"fields": "access_token", "access_token": sys_token})))["access_token"]
    url = GRAPH + PAGE_ID + "/videos?" + urllib.parse.urlencode({
        "fields": "id,title,description,created_time,length,format{width,height}", "limit": 50, "access_token": page_token})
    out = []
    while url:
        res = http_json(urllib.request.Request(url))
        out += res.get("data", [])
        url = res.get("paging", {}).get("next")
    out.sort(key=lambda v: v["created_time"])
    return out, page_token


# ---------- YouTube ----------

class YouTube:
    def __init__(self):
        cid, secret, refresh = env("YOUTUBE_CLIENT_ID"), env("YOUTUBE_CLIENT_SECRET"), env("YOUTUBE_REFRESH_TOKEN")
        if not (cid and secret and refresh):
            raise SystemExit("ไม่พบ YOUTUBE_CLIENT_ID / _SECRET / _REFRESH_TOKEN — รัน yt_auth.py ก่อน")
        data = urllib.parse.urlencode({"client_id": cid, "client_secret": secret,
                                       "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
        self.token = http_json(urllib.request.Request("https://oauth2.googleapis.com/token", data=data))["access_token"]

    def call(self, path, params=None, body=None, method=None):
        url = YT + path + "?" + urllib.parse.urlencode(params or {})
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"), headers={
            "Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        return http_json(req)

    def uploads(self):
        up = self.call("channels", {"part": "contentDetails", "mine": "true"})["items"][0]
        pid = up["contentDetails"]["relatedPlaylists"]["uploads"]
        items, token = [], None
        while True:
            q = {"part": "snippet", "playlistId": pid, "maxResults": 50}
            if token:
                q["pageToken"] = token
            res = self.call("playlistItems", q)
            items += res.get("items", [])
            token = res.get("nextPageToken")
            if not token:
                return items

    def playlists(self):
        res = self.call("playlists", {"part": "snippet", "mine": "true", "maxResults": 50})
        return {p["snippet"]["title"]: p["id"] for p in res.get("items", [])}

    def create_playlist(self, title):
        return self.call("playlists", {"part": "snippet,status"}, {
            "snippet": {"title": title, "description": FOOTER, "defaultLanguage": "th"},
            "status": {"privacyStatus": "public"}})["id"]

    def add_to_playlist(self, playlist_id, video_id):
        self.call("playlistItems", {"part": "snippet"}, {"snippet": {
            "playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}})

    def upload(self, path, meta):
        """resumable upload: เปิด session ด้วย metadata แล้วส่งไฟล์ทั้งก้อน"""
        init = urllib.request.Request(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            data=json.dumps(meta).encode(), method="POST", headers={
                "Authorization": "Bearer " + self.token, "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(path.stat().st_size)})
        try:
            with urllib.request.urlopen(init, timeout=60) as r:
                session = r.headers["Location"]
        except urllib.error.HTTPError as e:
            raise SystemExit(f"เปิด upload session ไม่ได้: HTTP {e.code} {e.read().decode('utf-8', 'replace')}")
        # ส่งไฟล์แบบสตรีม — ไลฟ์ยาวเป็น GB ได้ ไม่โหลดทั้งไฟล์เข้าหน่วยความจำ (VM มี RAM 4 GB)
        with open(path, "rb") as f:
            req = urllib.request.Request(session, data=f, method="PUT", headers={
                "Content-Type": "video/mp4", "Content-Length": str(path.stat().st_size)})
            return http_json(req, timeout=3600)


# ---------- metadata ----------

def clean(text):
    return (text or "").replace("<", "‹").replace(">", "›").strip()


def first_line(text):
    for line in (text or "").splitlines():
        line = re.sub(r"#\S+", "", line).strip(" -–—|·:")
        if len(line) >= 4:
            return line
    return ""


def thai_date(iso):
    d = datetime.fromisoformat(iso.replace("+0000", "+00:00"))
    return f"{d.day} {THAI_MONTHS[d.month - 1]} {d.year + 543}"


def topic_of(v):
    text = f"{v.get('title', '')}\n{v.get('description', '')}"
    best, score = None, 0
    for name, kws in TOPICS:
        s = sum(text.count(k) for k in kws)
        if s > score:
            best, score = name, s
    return best


def is_vertical(v):
    """ภาพตั้งหรือจัตุรัส — YouTube นับเป็น Shorts เฉพาะคลิปแบบนี้ คลิปแนวนอนเป็นวิดีโอปกติเสมอ"""
    fmt = max((v.get("format") or []), key=lambda f: f.get("width", 0) * f.get("height", 0), default={})
    return bool(fmt) and fmt.get("height", 0) >= fmt.get("width", 1)


def build_meta(v):
    short = (v.get("length") or 0) <= SHORTS_MAX and is_vertical(v)
    title = clean(v.get("title")) or clean(first_line(v.get("description")))
    if not title:
        title = "CivicSpace · " + thai_date(v["created_time"])
    limit = 90 if short else 100          # เผื่อที่ให้ " #Shorts"
    if len(title) > limit:
        cut = title[: limit - 1]
        space = cut.rfind(" ")
        title = (cut[:space] if space > limit * 0.6 else cut).rstrip(" ,.…") + "…"
    if short and "#shorts" not in title.lower():
        title += " #Shorts"
    desc = clean(v.get("description"))
    tail = f"{FOOTER}\nติดตามบน Facebook: {PAGE_URL}\nเผยแพร่ครั้งแรกบนเพจ {thai_date(v['created_time'])}"
    desc = (desc + "\n\n" if desc else "") + tail
    if short:
        desc += "\n#Shorts"
    tags = sorted({t.lstrip("#") for t in re.findall(r"#[^\s#]+", v.get("description") or "")})[:15]
    return {
        "snippet": {"title": title, "description": desc[:4900], "tags": tags + ["CivicSpace"],
                    "categoryId": CATEGORY_ID, "defaultLanguage": "th", "defaultAudioLanguage": "th"},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "embeddable": True},
    }, short


# ---------- state ----------

def load_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.is_file() else {}


def save_state(state):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(STATE)


def norm(s):
    return re.sub(r"[\s\W_]+", "", (s or "").lower())


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan", type=int, nargs="?", const=10, metavar="N")
    g.add_argument("--upload", type=int, metavar="N")
    g.add_argument("--status", action="store_true")
    g.add_argument("--match-existing", action="store_true")
    ap.add_argument("--fresh-only", action="store_true",
                    help="กับ --upload: ลงเฉพาะคลิปที่เพจเพิ่งโพสต์ (ไม่แตะคิวคลิปเก่า)")
    a = ap.parse_args()

    videos, page_token = page_videos()
    state = load_state()
    # คิว: คลิปใหม่ (โพสต์ภายใน FRESH_DAYS) ขึ้นก่อน ที่เหลือไล่จากเก่าไปใหม่
    cutoff = datetime.now(timezone.utc).timestamp() - FRESH_DAYS * 86400
    fresh = lambda v: datetime.fromisoformat(v["created_time"].replace("+0000", "+00:00")).timestamp() >= cutoff
    pending = [v for v in videos if v["id"] not in state]
    pending = [v for v in pending if fresh(v)][::-1] + [v for v in pending if not fresh(v)]

    if a.status:
        print(f"เพจมีวิดีโอ {len(videos)} | ลง YouTube แล้ว {len(videos) - len(pending)} | เหลือ {len(pending)}")
        if pending:
            print(f"คลิปถัดไป: {thai_date(pending[0]['created_time'])} {build_meta(pending[0])[0]['snippet']['title']}")
        return

    if a.match_existing:
        yt = YouTube()
        for it in yt.uploads():
            s = it["snippet"]
            vid = s["resourceId"]["videoId"]
            if any(x.get("youtube_id") == vid for x in state.values()):
                continue
            key = norm(s["title"].split("|")[0])[:40]
            best, ratio = None, 0.0
            for v in pending:
                cand = norm(v.get("title") or first_line(v.get("description")))[:40]
                r = difflib.SequenceMatcher(None, key, cand).ratio() if cand else 0
                if r > ratio:
                    best, ratio = v, r
            if best and ratio >= 0.6:
                state[best["id"]] = {"youtube_id": vid, "source": "existing", "title": s["title"],
                                     "matched_at": datetime.now(timezone.utc).isoformat()}
                pending.remove(best)
                print(f"✓ {ratio:.2f}  YT {s['title'][:50]}  ←  FB {best['id']} {thai_date(best['created_time'])}")
            else:
                print(f"· ไม่พบคู่บนเพจ: {s['title'][:60]}")
        save_state(state)
        return

    if a.plan is not None:
        print(f"เหลือ {len(pending)} คลิป · แสดง {min(a.plan, len(pending))} คลิปถัดไป\n")
        for v in pending[: a.plan]:
            meta, short = build_meta(v)
            sn = meta["snippet"]
            print(f"[{thai_date(v['created_time'])} · {int(v.get('length') or 0)}s · {'Shorts' if short else 'วิดีโอ'}] "
                  f"เพลย์ลิสต์: {topic_of(v) or '-'}")
            print("  ชื่อ: " + sn["title"])
            print("  คำอธิบาย: " + sn["description"][:160].replace("\n", " ⏎ ") + ("…" if len(sn["description"]) > 160 else ""))
            print()
        return

    if a.fresh_only:
        pending = [v for v in pending if fresh(v)]
        if not pending:
            print(f"ไม่มีคลิปใหม่ในรอบ {FRESH_DAYS} วันที่ยังไม่ได้ลง YouTube")
            return
    if not pending:
        print("ลงครบทุกคลิปของเพจแล้ว")
        return
    yt = YouTube()
    lists = yt.playlists()
    done = []
    for v in pending[: a.upload]:
        meta, short = build_meta(v)
        src = http_json(urllib.request.Request(GRAPH + v["id"] + "?" + urllib.parse.urlencode(
            {"fields": "source", "access_token": page_token}))).get("source")
        if not src:
            print(f"⚠️ ขอไฟล์ {v['id']} ไม่ได้ (คลิปอาจถูกลบ) — ข้าม")
            state[v["id"]] = {"skipped": "no source", "at": datetime.now(timezone.utc).isoformat()}
            save_state(state)
            continue
        print(f"→ {meta['snippet']['title']}", flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "video.mp4"
            with urllib.request.urlopen(src, timeout=600) as r, open(path, "wb") as f:
                shutil.copyfileobj(r, f)
            res = yt.upload(path, meta)
        vid = res["id"]
        topic = topic_of(v)
        if topic:
            if topic not in lists:
                lists[topic] = yt.create_playlist(topic)
            yt.add_to_playlist(lists[topic], vid)
        state[v["id"]] = {"youtube_id": vid, "title": meta["snippet"]["title"], "playlist": topic,
                          "shorts": short, "uploaded_at": datetime.now(timezone.utc).isoformat()}
        save_state(state)
        url = f"https://youtu.be/{vid}"
        done.append(url)
        print(f"   ✓ {url}" + (f"  · {topic}" if topic else ""), flush=True)
    print(f"\nลงแล้ว {len(done)} คลิป · เหลือ {len(pending) - len(pending[: a.upload])}")


if __name__ == "__main__":
    main()
