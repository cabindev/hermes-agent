#!/usr/bin/env python3
"""ลงคลิปจากเพจ Facebook CivicSpace เป็น Reels บน Instagram @civicspace.th

    python ig_reels.py --dry-run        ดูคิวที่ยังไม่ได้ลง (ไม่แตะ Instagram)
    python ig_reels.py --post 1         ลงคลิปถัดไปในคิว 1 คลิป
    python ig_reels.py --status         ดูว่าลงอะไรไปแล้วบ้าง
    python ig_reels.py --insights       ยอดวิว/ไลก์/แชร์ ของ Reels ที่ลงแล้ว (JSON ให้ agent สรุป)

คิวอยู่ใน queue.json ข้างสคริปต์นี้: รายการ {fb_video_id, title, caption} เรียงตามลำดับที่จะลง
ที่ลงแล้วจดไว้ใน $HERMES_HOME/instagram_reels_posted.json (ค่าเริ่มต้น ~/.hermes) จึงรันซ้ำได้
โดยไม่ลงซ้ำ — ปลอดภัยพอจะตั้ง cron วันละครั้ง

ขั้นตอนต่อคลิป
  1. ขอ URL ไฟล์วิดีโอต้นฉบับจาก Graph (field `source` — URL มีอายุสั้น จึงขอใหม่ทุกครั้ง)
  2. โหลดไฟล์มาแปลงเสียงเป็น AAC-LC + faststart ด้วย ffmpeg (ไฟล์ดิบจากเพจ IG ไม่รับ)
  3. สร้าง container แบบ REELS (resumable) แล้วอัปโหลดไฟล์ตรงไปที่ rupload.facebook.com
  4. รอจน container ประมวลผลเสร็จ (status_code = FINISHED)
  5. media_publish แล้วจดผลลงไฟล์ posted

credential: FACEBOOK_SYSTEM_TOKEN (system user hermes-insights) จาก env หรือ .env ของ Hermes
แลกเป็น page token ก่อนใช้ ต้องมีสิทธิ์ instagram_basic + instagram_content_publish (+ instagram_manage_insights สำหรับ --insights)

ใช้แค่ stdlib + คำสั่ง ffmpeg
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

GRAPH = "https://graph.facebook.com/v21.0/"
PAGE_ID = "728353493701593"
TIMEOUT = 60
POLL_EVERY = 10          # วินาที
POLL_MAX = 60            # 60 x 10 วิ = รอสูงสุด 10 นาทีต่อคลิป
# metric ที่ Reels ตอบจริงบน v21 (plays ถูกถอดแล้ว — ขอแล้วได้ error #100)
INSIGHT_METRICS = "views,reach,likes,comments,shares,saved,total_interactions"

HERE = Path(__file__).resolve().parent
QUEUE = HERE / "queue.json"

ENV_FILES = [
    os.environ.get("HERMES_HOME", "") and Path(os.environ["HERMES_HOME"]) / ".env",
    Path.home() / ".hermes" / ".env",
    Path("/opt/data/.env"),
    Path.cwd() / ".env",
]


def hermes_home():
    return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")


POSTED = hermes_home() / "instagram_reels_posted.json"
FAILED = hermes_home() / "instagram_reels_failed.json"   # fb_video_id → จำนวนครั้งที่ลงไม่ผ่าน


def env(key):
    if os.environ.get(key):
        return os.environ[key]
    for f in ENV_FILES:
        if f and Path(f).is_file():
            for line in Path(f).read_text(encoding="utf-8").splitlines():
                if line.startswith(key + "="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def call(path, params=None, method="GET"):
    params = dict(params or {})
    data = None
    url = GRAPH + path
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(body)["error"].get("message", body)
        except Exception:
            msg = body
        raise SystemExit(f"Graph error on {path}: {msg}")


def load_json(p, default):
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else default


def save_posted(posted):
    POSTED.parent.mkdir(parents=True, exist_ok=True)
    tmp = POSTED.with_suffix(".tmp")
    tmp.write_text(json.dumps(posted, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(POSTED)


def tokens():
    sys_token = env("FACEBOOK_SYSTEM_TOKEN")
    if not sys_token:
        raise SystemExit("ไม่พบ FACEBOOK_SYSTEM_TOKEN ใน env หรือ .env")
    page = call(PAGE_ID, {"fields": "access_token,instagram_business_account",
                          "access_token": sys_token})
    ig = (page.get("instagram_business_account") or {}).get("id")
    if not ig:
        raise SystemExit("เพจยังไม่เห็นบัญชี Instagram — token ขาด instagram_basic หรือยังไม่ได้ผูก IG กับเพจ")
    return page["access_token"], ig


UPLOAD_TRIES = 5


def prepare_file(src_url, workdir):
    """โหลดไฟล์จากเพจแล้วจัดให้ตรงสเปก Reels

    ไฟล์ที่ Facebook เสิร์ฟมาใช้เสียง HE-AAC 44.1kHz และไม่ได้วาง moov atom ไว้ต้นไฟล์
    Instagram จึงปฏิเสธ (error 2207076) — แปลงเสียงเป็น AAC-LC 48kHz + faststart
    ภาพไม่แตะ (copy) จึงไม่เสียคุณภาพและเร็ว
    """
    raw = workdir / "raw.mp4"
    out = workdir / "reel.mp4"
    with urllib.request.urlopen(src_url, timeout=300) as r, open(raw, "wb") as f:
        shutil.copyfileobj(r, f)
    if not shutil.which("ffmpeg"):
        raise SystemExit("ต้องมี ffmpeg เพื่อแปลงไฟล์ให้ตรงสเปก Instagram")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-c:v", "copy",
                    "-c:a", "aac", "-profile:a", "aac_low", "-ar", "48000", "-b:a", "128k",
                    "-movflags", "+faststart", str(out)], check=True)
    return out


def upload(container_uri, path, page_token):
    data = path.read_bytes()
    req = urllib.request.Request(container_uri, data=data, method="POST", headers={
        "Authorization": "OAuth " + page_token,
        # ไม่ใส่ urllib จะติดป้าย application/x-www-form-urlencoded ให้ไฟล์วิดีโอ
        "Content-Type": "application/octet-stream",
        "offset": "0",
        "file_size": str(len(data)),
    })
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit("อัปโหลดไฟล์ไม่ผ่าน: " + e.read().decode("utf-8", "replace"))
    if not res.get("success"):
        raise SystemExit(f"อัปโหลดไฟล์ไม่ผ่าน: {res}")


def post_one(item, page_token, ig):
    src = call(item["fb_video_id"], {"fields": "source", "access_token": page_token}).get("source")
    if not src:
        raise SystemExit(f"ขอไฟล์วิดีโอ {item['fb_video_id']} ไม่ได้ (คลิปอาจถูกลบจากเพจ)")

    with tempfile.TemporaryDirectory() as tmp:
        path = prepare_file(src, Path(tmp))
        # rupload ตอบ ProcessingFailedError แบบสุ่ม: ไฟล์และแคปชันเดียวกันล้ม 2 รอบแล้วผ่านรอบที่ 3
        # (ทดสอบ 9 ธ.ค. 2569) container ที่ล้มใช้ต่อไม่ได้ จึงสร้างใหม่ทุกรอบ
        for attempt in range(1, UPLOAD_TRIES + 1):
            c = call(f"{ig}/media", {"media_type": "REELS", "upload_type": "resumable",
                                     "caption": item["caption"], "share_to_feed": "true",
                                     "access_token": page_token}, method="POST")
            cid = c["id"]
            try:
                upload(c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/v21.0/{cid}",
                       path, page_token)
                break
            except SystemExit:
                if attempt == UPLOAD_TRIES:
                    raise
                print(f"   อัปโหลดไม่ผ่าน (รอบ {attempt}/{UPLOAD_TRIES}) ลองใหม่", flush=True)
                time.sleep(20)
    print(f"   container {cid} — อัปโหลดแล้ว รอ Instagram ประมวลผล", flush=True)

    for _ in range(POLL_MAX):
        time.sleep(POLL_EVERY)
        st = call(cid, {"fields": "status_code,status", "access_token": page_token})
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Instagram ประมวลผลไม่ผ่าน: {st.get('status')}")
    else:
        raise SystemExit("รอเกิน 10 นาทีแล้ว container ยังไม่เสร็จ — ลองรันใหม่ภายหลัง")

    m = call(f"{ig}/media_publish", {"creation_id": cid, "access_token": page_token}, method="POST")
    link = call(m["id"], {"fields": "permalink", "access_token": page_token}).get("permalink")
    return m["id"], link


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true", help="แสดงคิวที่ยังไม่ได้ลง")
    g.add_argument("--post", type=int, metavar="N", help="ลง N คลิปถัดไป")
    g.add_argument("--status", action="store_true", help="แสดงที่ลงไปแล้ว")
    g.add_argument("--insights", action="store_true", help="ยอดวิว/การมีส่วนร่วมของ Reels ที่ลงแล้ว (JSON)")
    a = ap.parse_args()

    queue = load_json(QUEUE, [])
    posted = load_json(POSTED, {})
    failed = load_json(FAILED, {})
    pending = [q for q in queue if q["fb_video_id"] not in posted]
    # คลิปที่ Instagram ไม่รับ ไปต่อท้ายคิว ไม่ให้ขวางคลิปอื่นทุกวัน
    pending.sort(key=lambda q: failed.get(q["fb_video_id"], 0))

    if a.insights:
        page_token, ig = tokens()
        acct = call(ig, {"fields": "username,followers_count,media_count", "access_token": page_token})
        rows = []
        for q in queue:
            p = posted.get(q["fb_video_id"])
            if not p:
                continue
            ins = call(f"{p['ig_media_id']}/insights", {"metric": INSIGHT_METRICS,
                                                        "access_token": page_token})
            row = {"title": q["title"], "posted_at": p["posted_at"][:10], "permalink": p.get("permalink")}
            row.update({d["name"]: d["values"][0]["value"] for d in ins.get("data", [])})
            rows.append(row)
        print(json.dumps({"account": acct, "reels": rows}, ensure_ascii=False, indent=2))
        return

    if a.status:
        for q in queue:
            p = posted.get(q["fb_video_id"])
            print(("✓ " + p["posted_at"][:16] + " " + (p.get("permalink") or "")) if p else "· รอลง", "|", q["title"])
        return

    if a.dry_run:
        print(f"ลงแล้ว {len(posted)} | รอลง {len(pending)}  (ไฟล์บันทึก: {POSTED})\n")
        for i, q in enumerate(pending, 1):
            print(f"{i}. {q['title']}  [fb {q['fb_video_id']}]")
            print("   " + q["caption"].replace("\n", "\n   ") + "\n")
        return

    if not pending:
        print("คิวว่าง — ลงครบทุกคลิปแล้ว")
        return
    page_token, ig = tokens()
    done = tried = 0
    for q in pending:
        if done >= a.post:
            break
        print(f"→ {q['title']}", flush=True)
        try:
            media_id, link = post_one(q, page_token, ig)
        except SystemExit as e:
            failed[q["fb_video_id"]] = failed.get(q["fb_video_id"], 0) + 1
            FAILED.write_text(json.dumps(failed, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"   ข้ามไปก่อน: {e}\n   (เลื่อนไปท้ายคิว แล้วลงคลิปถัดไปแทน)", flush=True)
            tried += 1
            if tried >= 2 or q is pending[-1]:
                raise SystemExit("ลงไม่สำเร็จ หยุดไว้ก่อน")
            continue
        done += 1
        failed.pop(q["fb_video_id"], None)
        FAILED.write_text(json.dumps(failed, ensure_ascii=False, indent=2), encoding="utf-8")
        posted[q["fb_video_id"]] = {"ig_media_id": media_id, "permalink": link,
                                    "posted_at": datetime.now(timezone.utc).isoformat()}
        save_posted(posted)
        print(f"   ✓ ลงแล้ว {link}")


if __name__ == "__main__":
    main()
