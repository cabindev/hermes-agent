#!/usr/bin/env python3
"""ลงภาพนิ่ง (ดีไซน์ SOBER SPACE) บน Instagram @civicspace.th วันละ 1 ชิ้นตามปฏิทินใน queue.json

    python ig_posts.py --status          ปฏิทินทั้งหมด: ลงแล้ว (ลิงก์) / รอลง
    python ig_posts.py --dry-run         ชิ้นที่ยังไม่ลง พร้อมแคปชันเต็ม และเช็กว่า URL ภาพเปิดได้
    python ig_posts.py --post-due [--slot morning|evening]
                                         ลงชิ้นของวันนี้ในรอบนั้น (เวลาไทย) — สิ่งที่ cron เรียก
    python ig_posts.py --post-id ID      ลงชิ้นที่ระบุทันที (ข้ามวันที่)
    python ig_posts.py --insights        ยอด reach/likes/saves/shares ของชิ้นที่ลงแล้ว (JSON)

queue.json: รายการ {id, date "YYYY-MM-DD", slot?, image "designs/x.jpg" | images [..คารูเซล..], title, caption}
slot: "morning" (cron 07:30) สำหรับชิ้นที่เนื้อหาเป็นตอนเช้า ไม่ใส่ = "evening" (cron 17:30)
Instagram ดึงภาพจาก URL สาธารณะเท่านั้น ภาพจึงอยู่ใน repo (fork สาธารณะ) แล้วอ้างผ่าน
raw.githubusercontent.com — ภาพใหม่ต้อง push ขึ้น main ก่อนถึงวันลง
ภาพต้องเป็น JPEG สัดส่วน 4:5 ถึง 1.91:1 (1080x1350 พอดี) — 3:4 (1080x1440) API ไม่รับ

--post-due เลือก: ชิ้นที่ date = วันนี้ และ slot ตรงกับรอบ ถ้าไม่มี → ชิ้นค้างที่เก่าที่สุด (date < วันนี้) ลงสูงสุด 1 ชิ้นต่อครั้ง
วันพิเศษ (คริสต์มาส ปีใหม่) จึงลงตรงวันเสมอ แม้วันก่อนหน้าจะพลาด
ที่ลงแล้วจดใน $HERMES_HOME/instagram_posts_posted.json จึงรันซ้ำได้ไม่ลงซ้ำ ไม่มีชิ้นให้ลง = ไม่พิมพ์อะไร

credential: FACEBOOK_SYSTEM_TOKEN (system user hermes-insights) จาก env หรือ .env ของ Hermes
ใช้แค่ stdlib
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

GRAPH = "https://graph.facebook.com/v21.0/"
PAGE_ID = "728353493701593"
RAW_BASE = "https://raw.githubusercontent.com/cabindev/hermes-agent/main/skills/social-media/instagram-posts/"
BKK = timezone(timedelta(hours=7))
TIMEOUT = 60
INSIGHT_METRICS = ["views,reach,likes,comments,shares,saved,total_interactions",
                   "reach,likes,comments,shares,saved,total_interactions"]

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


POSTED = hermes_home() / "instagram_posts_posted.json"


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
    url, data = GRAPH + path, None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method), timeout=TIMEOUT) as r:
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
    page = call(PAGE_ID, {"fields": "access_token,instagram_business_account", "access_token": sys_token})
    ig = (page.get("instagram_business_account") or {}).get("id")
    if not ig:
        raise SystemExit("เพจยังไม่เห็นบัญชี Instagram — token ขาด instagram_basic หรือยังไม่ได้ผูก IG กับเพจ")
    return page["access_token"], ig


def image_url(item):
    return RAW_BASE + (item.get("images") or [item["image"]])[0]


def url_check(url):
    """"ok" | "missing" (404 หรือไม่ใช่ JPEG — ลงไม่ได้แน่) | "unknown" (429/เน็ต — GitHub
    จำกัดการเรียกจาก IP คลาวด์ร่วม แต่ Instagram ดึงจาก IP ของ Meta เอง จึงลองลงต่อได้)"""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            return "ok" if r.headers.get("Content-Type", "").startswith("image/jpeg") else "missing"
    except urllib.error.HTTPError as e:
        return "missing" if e.code == 404 else "unknown"
    except Exception:
        return "unknown"


def today():
    return datetime.now(BKK).date().isoformat()


def due_item(queue, posted, slot="evening"):
    pending = [q for q in queue if q["id"] not in posted]
    t = today()
    for q in pending:
        if q["date"] == t and q.get("slot", "evening") == slot:
            return q
    if any(q["date"] == t for q in pending):
        return None          # ชิ้นของวันนี้รอรอบของมันเอง ไม่ลงชิ้นค้างแทรก
    overdue = sorted((q for q in pending if q["date"] < t), key=lambda q: q["date"])
    return overdue[0] if overdue else None


def make_container(ig, params, page_token):
    """สร้าง container แล้วรอจน FINISHED คืน id"""
    for attempt in range(3):          # Instagram ดึงภาพไม่สำเร็จบ้าง (รวมถึง GitHub ตอบ 429) — รอแล้วลองใหม่
        try:
            c = call(f"{ig}/media", dict(params, access_token=page_token), method="POST")
            break
        except SystemExit:
            if attempt == 2:
                raise
            time.sleep(90)
    cid = c["id"]
    for _ in range(30):
        st = call(cid, {"fields": "status_code,status", "access_token": page_token})
        if st.get("status_code") == "FINISHED":
            return cid
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Instagram ประมวลผลภาพไม่ผ่าน: {st.get('status')}")
        time.sleep(5)
    raise SystemExit("รอ container เกิน 150 วินาที — ลองรันใหม่ภายหลัง")


def post_one(item, page_token, ig):
    """ภาพเดี่ยว ("image") หรือคารูเซล ("images": 2–10 ภาพ ตามลำดับที่ปัด)"""
    imgs = item.get("images") or [item["image"]]
    urls = [RAW_BASE + i for i in imgs]
    for url in urls:
        if url_check(url) == "missing":
            raise SystemExit(f"ไม่มีภาพ หรือไม่ใช่ JPEG: {url} — push ภาพขึ้น main แล้วหรือยัง")
    if len(urls) == 1:
        cid = make_container(ig, {"image_url": urls[0], "caption": item["caption"]}, page_token)
    else:
        kids = [make_container(ig, {"image_url": u, "is_carousel_item": "true"}, page_token) for u in urls]
        cid = make_container(ig, {"media_type": "CAROUSEL", "children": ",".join(kids),
                                  "caption": item["caption"]}, page_token)
    m = call(f"{ig}/media_publish", {"creation_id": cid, "access_token": page_token}, method="POST")
    link = call(m["id"], {"fields": "permalink", "access_token": page_token}).get("permalink")
    return m["id"], link


def publish(item, posted, page_token, ig):
    media_id, link = post_one(item, page_token, ig)
    posted[item["id"]] = {"ig_media_id": media_id, "permalink": link,
                          "posted_at": datetime.now(timezone.utc).isoformat()}
    save_posted(posted)
    print(f"✓ {item['title']}\n{link}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--status", action="store_true")
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--post-due", action="store_true")
    g.add_argument("--post-id", metavar="ID")
    g.add_argument("--insights", action="store_true")
    ap.add_argument("--slot", choices=("morning", "evening"), default="evening",
                    help="รอบของ --post-due (ค่าเริ่มต้น evening)")
    a = ap.parse_args()

    queue = load_json(QUEUE, [])
    posted = load_json(POSTED, {})

    if a.status:
        for q in queue:
            p = posted.get(q["id"])
            print(q["date"], "✓ " + (p.get("permalink") or "") if p else "· รอลง", "|", q["title"])
        return

    if a.dry_run:
        for q in queue:
            if q["id"] in posted:
                continue
            ok = {"ok": "ภาพพร้อม", "missing": "⚠️ ไม่มีภาพ",
                  "unknown": "? เช็กไม่ได้ตอนนี้ (GitHub จำกัดการเรียก)"}[url_check(image_url(q))]
            print(f"{q['date']}  {q['title']}  [{q['id']}] {ok}")
            print("   " + q["caption"].replace("\n", "\n   ") + "\n")
        return

    if a.insights:
        page_token, ig = tokens()
        acct = call(ig, {"fields": "username,followers_count,media_count", "access_token": page_token})
        rows = []
        for q in queue:
            p = posted.get(q["id"])
            if not p:
                continue
            row = {"title": q["title"], "date": q["date"], "permalink": p.get("permalink")}
            for metrics in INSIGHT_METRICS:
                try:
                    ins = call(f"{p['ig_media_id']}/insights", {"metric": metrics, "access_token": page_token})
                    row.update({d["name"]: d["values"][0]["value"] for d in ins.get("data", [])})
                    break
                except SystemExit:
                    continue
            rows.append(row)
        print(json.dumps({"account": acct, "posts": rows}, ensure_ascii=False, indent=2))
        return

    if a.post_id:
        item = next((q for q in queue if q["id"] == a.post_id), None)
        if not item:
            raise SystemExit(f"ไม่มี id {a.post_id} ใน queue.json")
        if item["id"] in posted:
            raise SystemExit(f"{a.post_id} ลงไปแล้ว: {posted[item['id']].get('permalink')}")
        publish(item, posted, *tokens())
        return

    item = due_item(queue, posted, a.slot)
    if item:
        publish(item, posted, *tokens())


if __name__ == "__main__":
    main()
