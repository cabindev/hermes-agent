#!/usr/bin/env python3
"""ลงงานใหม่ของเพจ CivicSpace ทีเดียว: เว็บ civicspace + YouTube

    python publish_new.py              โพสต์ 3 วันล่าสุดเข้าเว็บ แล้วลงคลิปใหม่ขึ้น YouTube
    python publish_new.py --since 7d   ย้อนไกลขึ้น (เว็บ) — YouTube ลงเฉพาะคลิปที่เพจเพิ่งโพสต์เสมอ
    python publish_new.py --dry-run    ดูว่าจะเข้าเว็บกี่โพสต์ (ไม่เขียนอะไร ไม่อัป YouTube)
    python publish_new.py --quiet      ไม่พิมพ์อะไรเลยถ้าไม่มีงานใหม่และไม่มีอะไรพัง (ใช้กับ cron ทุกคืน)

เว็บ: เรียก POST {CIVICBLOGS_URL}/api/v1/import/facebook/ ด้วย X-Import-Key = CIVICBLOGS_IMPORT_KEY
     เซิร์ฟเวอร์เว็บรัน import_facebook_posts เอง (กันซ้ำด้วย source_id) — Hermes ไม่ต้องมีรหัสฐานข้อมูล
YouTube: yt_upload.py --upload 5 --fresh-only (คิวคลิปเก่ายังเป็นหน้าที่ของ cron yt-upload-daily)
IG ไม่อยู่ในคำสั่งนี้ — คัดคลิปและเขียนแคปชันเอง (สกิล instagram-reels)

ทั้งสองส่วนรันแยกกัน ส่วนหนึ่งพังอีกส่วนยังทำต่อ จบด้วย exit 1 ถ้ามีส่วนไหนพัง
"""

import argparse
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from yt_upload import env  # noqa: E402  อ่าน .env ชุดเดียวกัน

TIMEOUT = 300     # import ที่โหลดรูปปกหลายรูปใช้เวลา — gunicorn ฝั่งเว็บตัดที่ 120 วิ


def web(since, dry):
    base, key = env("CIVICBLOGS_URL"), env("CIVICBLOGS_IMPORT_KEY")
    if not (base and key):
        return False, "ไม่พบ CIVICBLOGS_URL / CIVICBLOGS_IMPORT_KEY ใน .env"
    req = urllib.request.Request(
        base.rstrip("/") + "/api/v1/import/facebook/", method="POST",
        data=json.dumps({"since": since, "status": "published", "dry_run": dry}).encode(),
        headers={"Content-Type": "application/json", "X-Import-Key": key})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if e.code == 404:
            return False, "เว็บยังไม่เปิด endpoint นำเข้า (ยังไม่ได้ตั้ง IMPORT_API_KEY หรือยังไม่ deploy)"
        try:
            body = json.loads(body).get("error", body)
        except ValueError:
            pass
        return False, f"HTTP {e.code}: {str(body)[:500]}"
    except Exception as e:
        return False, f"เรียกเว็บไม่ได้: {e}"
    out = res.get("output", "")
    # สรุปคือบรรทัดที่ขึ้นต้นด้วย + (โพสต์ที่นำเข้า) กับบรรทัดสรุปจำนวน
    keep = [l for l in out.splitlines() if l.lstrip().startswith(("+", "นำเข้า", "จะนำเข้า", "ไม่มีโพสต์"))]
    return bool(res.get("ok")), "\n".join(keep) or out[-800:]


def youtube():
    r = subprocess.run([sys.executable, str(HERE / "yt_upload.py"), "--upload", "5", "--fresh-only"],
                       capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", default="3d", help="ช่วงโพสต์ที่ดึงเข้าเว็บ เช่น 3d, 7d, 2026-12-01")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--quiet", action="store_true",
                    help="ไม่พิมพ์อะไรถ้าไม่มีงานใหม่และไม่มีส่วนไหนพัง — cron no-agent ที่ stdout ว่างจะไม่ส่งข้อความ")
    a = ap.parse_args()

    ok_web, msg_web = web(a.since, a.dry_run)
    ok_yt, msg_yt = (True, "") if a.dry_run else youtube()

    new_web = "\n  +" in "\n" + msg_web or msg_web.lstrip().startswith("+")
    new_yt = "youtu.be/" in msg_yt
    if a.quiet and ok_web and ok_yt and not new_web and not new_yt:
        return

    print(("🌐 เว็บ civicspace" + (" [ทดลอง]" if a.dry_run else "")) + ("" if ok_web else " ⚠️"))
    print(msg_web + "\n")
    if not a.dry_run:
        print("▶️ YouTube @illutionstate" + ("" if ok_yt else " ⚠️"))
        print(msg_yt)
    sys.exit(0 if ok_web and ok_yt else 1)


if __name__ == "__main__":
    main()
