---
name: youtube-uploads
description: "Publish CivicSpace page posts to the web and YouTube."
version: 1.1.0
author: cabindev + Hermes Agent
license: MIT
platforms: [macos, linux]
prerequisites:
  commands: [python3]
metadata:
  hermes:
    tags: [youtube, shorts, facebook, civicspace, playlists]
    category: social-media
    related_skills: [instagram-reels, facebook-page-monitor]
---

# YouTube Uploads Skill

นำวิดีโอ **ทุกคลิป** ของเพจ Facebook CivicSpace ไปลงช่อง YouTube **civic space (@illutionstate)**
ตั้งแต่คลิปแรก (ก.ย. 2568) ถึงปัจจุบัน และคลิปใหม่ที่เพจโพสต์ในอนาคต ชื่อ คำอธิบาย และเพลย์ลิสต์
สร้างอัตโนมัติจากข้อความบนเพจ ไม่ต้องทำคิวเอง (ต่างจาก IG ที่คัดคลิปและเขียนแคปชันเอง)
ไม่ตอบคอมเมนต์ ไม่ลบคลิป ไม่แก้คลิปที่คนอัปเองบนช่อง

## When to Use

- "YouTube ลงไปกี่คลิปแล้ว" / "เหลืออีกเท่าไหร่" → `--status`
- "คลิปต่อไปที่จะขึ้น YouTube คืออะไร" → `--plan`
- "ลงงานใหม่" / "เอาโพสต์ล่าสุดขึ้นเว็บกับ YouTube" → `publish_new.py` (คำสั่งเดียว ทั้งเว็บและ YouTube)
- "ลงคลิปนี้ขึ้น YouTube ตอนนี้เลย" → `--upload 1` (คลิปใหม่ 3 วันล่าสุดอยู่หัวคิวอยู่แล้ว)
- ข้อความเตือนจาก cron `yt-upload-daily` → ดู Pitfalls

## Prerequisites

- `FACEBOOK_SYSTEM_TOKEN` ใน `.env` (ตัวเดียวกับสกิล instagram-reels) ใช้อ่านวิดีโอเพจ
- `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` ใน `.env`
  ได้จาก `yt_auth.py` (OAuth ครั้งเดียว เจ้าของช่องล็อกอิน illutionstate@gmail.com กดอนุญาตเอง)
- Google Cloud project `civicspace-youtube` (เจ้าของ sdn.warehouse) · OAuth app "CivicSpace Uploader"
  **In production** — ถ้ากลับไปเป็น Testing refresh token จะหมดอายุทุก 7 วัน
- หน้า privacy policy ที่ app ผูกไว้: https://civicspace.sdnthailand.com/privacy (repo civicspace `app/privacy/page.tsx`)

## How to Run

ใช้ `terminal`:

```bash
SCRIPT=$(ls /opt/hermes/skills/social-media/youtube-uploads/yt_upload.py \
            ~/.hermes/skills/youtube-uploads/yt_upload.py 2>/dev/null | head -1)
python3 "$SCRIPT" --status            # ลงแล้ว/เหลือ + คลิปถัดไป
python3 "$SCRIPT" --plan 10           # ชื่อ/คำอธิบาย/เพลย์ลิสต์ของ 10 คลิปถัดไป (ไม่แตะ YouTube)
python3 "$SCRIPT" --upload 6          # อัปโหลด 6 คลิปถัดไป — ปกติให้ cron ทำ
python3 "$SCRIPT" --match-existing    # จับคู่คลิปที่คนอัปเองบนช่อง กันลงซ้ำ

# คำสั่งเดียว ลงงานใหม่ทั้งเว็บและ YouTube (ไฟล์อยู่ข้าง yt_upload.py)
python3 "$(dirname "$SCRIPT")/publish_new.py"              # โพสต์ 3 วันล่าสุด → เว็บ + คลิปใหม่ → YouTube
python3 "$(dirname "$SCRIPT")/publish_new.py" --since 7d   # ย้อนไกลขึ้น (เว็บ)
python3 "$(dirname "$SCRIPT")/publish_new.py" --dry-run    # ดูว่าจะเข้าเว็บกี่โพสต์
```

## Quick Reference

| สิ่ง | อยู่ที่ / ค่า |
|---|---|
| คิว | วิดีโอทั้งหมดของเพจ: คลิปใหม่ ≤ 3 วันก่อน แล้วไล่คลิปเก่าจากเก่าไปใหม่ |
| ที่ลงแล้ว | `$HERMES_HOME/youtube_uploaded.json` `{fb_video_id: {youtube_id, ...}}` — VM: `/opt/data/…` |
| งานรายวัน | VM cron `yt-upload-daily` · `0 3 * * *` UTC = **10:00 น.** · `--upload 6` · no-agent |
| สคริปต์ที่ cron เรียก | `/opt/data/scripts/yt_upload_daily.py` |
| ลงงานใหม่ทุกคืน | VM cron `publish-new-nightly` · `0 14 * * *` UTC = **21:00 น.** · `publish_new.py --quiet` ผ่าน `/opt/data/scripts/publish_new_nightly.py` · ไม่มีงานใหม่ = ไม่ส่งข้อความ |
| Shorts | คลิป **แนวตั้งหรือจัตุรัส** และยาว ≤ 180 วิ → เติม `#Shorts` · คลิปแนวนอนเป็นวิดีโอปกติเสมอ |
| เพลย์ลิสต์ | `TOPICS` ใน `yt_upload.py` (คำสำคัญชุดเดียวกับหมวดบนเว็บ civicblogs + Sober) สร้างให้ถ้ายังไม่มี |
| หมวดวิดีโอ | 29 Nonprofits & Activism · ภาษาไทย · ไม่ใช่เนื้อหาสำหรับเด็ก · สาธารณะ |
| endpoint เว็บ | civicblogs `blog/import_api.py` · App Settings ของ `civicspace` (rg `civicspace_group`): `IMPORT_API_KEY`, `FACEBOOK_PAGE_ID`, `FACEBOOK_PAGE_TOKEN` · Hermes `.env`: `CIVICBLOGS_URL`, `CIVICBLOGS_IMPORT_KEY` |
| โควตา | `videos.insert` 100 ครั้ง/วัน · อย่างอื่น 10,000 หน่วย/วัน (รีเซ็ตเที่ยงคืนเวลาแปซิฟิก) |

## Procedure

### รายงาน
1. `--status` แล้วสรุป: ลงไปกี่คลิป เหลือกี่คลิป คาดว่าครบเมื่อไหร่ (เหลือ ÷ 6 วัน)
2. ลิงก์ช่อง: https://www.youtube.com/@illutionstate

### ลงคลิปทันที
คลิปที่เพจโพสต์ภายใน 3 วันอยู่หัวคิวอยู่แล้ว รัน `--upload 1` ได้เลย แล้วตอบด้วยลิงก์ `youtu.be/...`

### ลงงานใหม่ (เว็บ + YouTube)
1. รัน `publish_new.py` — เว็บ: เรียก `POST /api/v1/import/facebook/` ของ civicblogs (header `X-Import-Key`)
   เซิร์ฟเวอร์เว็บรัน `import_facebook_posts --status published` เอง กันซ้ำด้วย source_id
   YouTube: `--upload 5 --fresh-only` ลงเฉพาะคลิปที่เพจเพิ่งโพสต์ คิวคลิปเก่าเป็นของ cron
2. ตอบด้วยสรุป: โพสต์ที่เข้าเว็บ (บรรทัด `+`) และลิงก์ YouTube
3. โพสต์ที่จับหมวดไม่ได้จะเข้า "อื่นๆ" — บอกผู้ใช้ให้จัดใหม่ในแอดมิน
4. IG ไม่อยู่ในคำสั่งนี้ (คัดเอง ดูสกิล instagram-reels)

ทุกคืน 21:00 cron `publish-new-nightly` ทำขั้นนี้เอง ส่งข้อความเฉพาะคืนที่มีงานใหม่หรือมีปัญหา
การตัดสินว่า "มีงานใหม่" ดูจากบรรทัด `+` ของฝั่งเว็บ และลิงก์ `youtu.be/` ของฝั่ง YouTube

### ทีมอัปคลิปเองบนช่อง
รัน `--match-existing` เพื่อจับคู่กับคลิปเพจ (เทียบชื่อ ≥ 0.6) **อ่านผลทุกบรรทัด** — เวทีเสวนาชื่อคล้ายกัน
เคยจับคู่สลับกัน (ลอยกระทงสาย ตาก ↔ เผาเทียนเล่นไฟ สุโขทัย) ถ้าผิดให้แก้ `youtube_uploaded.json` เอง

## Pitfalls

- **Shorts ตัดสินจากสัดส่วนภาพ ไม่ใช่แค่ความยาว** — คลิปแรกที่ลง (งานบวชอ่างทอง 1280×720) ใส่ #Shorts ไป
  แล้ว YouTube ถือเป็นวิดีโอปกติ สคริปต์จึงอ่าน `format{width,height}` จาก Graph ก่อน
- **ไฟล์ posted แยกตามเครื่อง** — ลงจาก Mac แล้วต้อง copy `youtube_uploaded.json` ไป VM ด้วย
  (`/opt/hermes-data/youtube_uploaded.json`, owner 10000) ไม่งั้น cron ลงซ้ำ ปกติให้ cron บน VM ลงที่เดียว
- **`invalid_grant`** = refresh token ใช้ไม่ได้แล้ว (เจ้าของช่องถอนสิทธิ์ เปลี่ยนรหัสผ่าน หรือ app ถูกตั้งกลับเป็น
  Testing) → ให้เจ้าของช่องรัน `yt_auth.py` ใหม่บน Mac แล้ว copy 3 ค่า YOUTUBE_* ไป `/opt/hermes-data/.env`
- **`quotaExceeded` / `uploadLimitExceeded`** — ช่องใหม่อาจถูกจำกัดจำนวนอัปต่อวันต่ำกว่าโควตา API รอวันถัดไป
  ไม่ต้องแก้อะไร คลิปที่ยังไม่ลงจะค้างหัวคิว
- **คลิปถูกลบจากเพจ** → จดเป็น `skipped` แล้วข้าม ไม่ค้างคิว
- ชื่อคลิปห้ามมี `<` `>` (YouTube ปฏิเสธ) สคริปต์แทนด้วย `‹ ›` ให้แล้ว
- **`publish_new.py` บอกว่าเว็บตอบ 404** = App Service ยังไม่มี `IMPORT_API_KEY` (endpoint ปิดตัวเองเมื่อไม่มีคีย์)
  · 403 = คีย์ใน `.env` ของ Hermes (`CIVICBLOGS_IMPORT_KEY`) ไม่ตรงกับ App Settings ของเว็บ
  · 502 + "ไม่พบ credential" = App Service ไม่มี `FACEBOOK_PAGE_ID` / `FACEBOOK_PAGE_TOKEN`
- อย่าใส่ตัวเลข token/secret ในแชทหรือ log — `yt_auth.py` ไม่พิมพ์ค่าเหล่านี้

## Verification

- `--status` ตัวเลข "ลงแล้ว" เพิ่มขึ้นตามจำนวนที่สั่ง
- เปิด `youtu.be/<id>` เห็นคลิป ชื่อ และอยู่ในเพลย์ลิสต์ที่ถูก · คลิปแนวตั้งเปิดผ่าน `/shorts/<id>` ได้
- บน VM: `docker exec -u 10000 hermes hermes cron list` — Last run ของ `yt-upload-daily` เป็น `ok`
