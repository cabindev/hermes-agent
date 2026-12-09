---
name: instagram-reels
description: "Post CivicSpace page videos as Instagram Reels."
version: 1.1.0
author: cabindev + Hermes Agent
license: MIT
platforms: [macos, linux]
prerequisites:
  commands: [python3, ffmpeg]
metadata:
  hermes:
    tags: [instagram, reels, facebook, civicspace, sober, genz]
    category: social-media
    related_skills: [facebook-page-monitor]
---

# Instagram Reels Skill

ดูแล Instagram **@civicspace.th** ซึ่งตั้งขึ้นเพื่อสื่อสารงาน #sober กับวัยรุ่น Gen Z โดยเฉพาะ
นำคลิปที่เคยลงเพจ Facebook CivicSpace ไปลงเป็น Reels วันละคลิปตามคิว พร้อมแคปชันที่เขียนใหม่
ให้เป็นภาษาวัยรุ่น และรายงานยอดวิว ไม่ผลิตคลิปใหม่ ไม่ตอบ DM ไม่ยิงโฆษณา
(สิทธิ์ที่ระบบมีบน IG คือ "เนื้อหา" กับ "ข้อมูลเชิงลึก" เท่านั้น)

## When to Use

- "IG ลงอะไรไปแล้ว" / "คลิปพรุ่งนี้คืออะไร" / "คิวหมดหรือยัง"
- "IG เป็นไงบ้าง" / "Reels ไหนคนดูเยอะ" → `--insights`
- "เพิ่มคลิป sober เข้าคิว IG" / "เลือกคลิปใหม่ลง IG" → ดู Procedure: เติมคิว
- ข้อความเตือนจาก cron `ig-reel-daily` ว่าลงไม่สำเร็จ → ดู Pitfalls

## Prerequisites

- `FACEBOOK_SYSTEM_TOKEN` ใน `.env` ของ Hermes — token ของ system user `hermes-insights`
  (ไม่หมดอายุ) มีสิทธิ์ `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`
- IG เป็นบัญชีธุรกิจ ผูกกับเพจ CivicSpace (`728353493701593`) แล้ว — IG account id `17841480849735115`
- คำสั่ง `ffmpeg` (มีทั้งใน Mac และในคอนเทนเนอร์บน VM)

## How to Run

ใช้ `terminal` รันสคริปต์ข้าง SKILL.md นี้:

```bash
SCRIPT=$(ls /opt/hermes/skills/social-media/instagram-reels/ig_reels.py \
            ~/.hermes/skills/instagram-reels/ig_reels.py 2>/dev/null | head -1)
python3 "$SCRIPT" --status      # ลงอะไรไปแล้ว + ลิงก์ และอะไรรอคิว
python3 "$SCRIPT" --dry-run     # คิวที่ยังไม่ได้ลง พร้อมแคปชันเต็ม (ไม่แตะ IG)
python3 "$SCRIPT" --insights    # ยอด views/reach/likes/comments/shares/saved เป็น JSON
python3 "$SCRIPT" --post 1      # ลงคลิปถัดไป — ปกติปล่อยให้ cron ทำ
```

## Quick Reference

| สิ่ง | อยู่ที่ |
|---|---|
| คิว `{fb_video_id, title, caption}` เรียงตามลำดับลง | `queue.json` ข้างสคริปต์ (อยู่ใน repo) |
| คลิปที่ลงแล้ว (กันลงซ้ำ) | `$HERMES_HOME/instagram_reels_posted.json` — VM: `/opt/data/…` |
| งานรายวัน | VM cron `ig-reel-daily` · `0 12 * * *` UTC = **19:00 น.** · no-agent |
| สคริปต์ที่ cron เรียก | `/opt/data/scripts/ig_reel_daily.py` (เรียก `--post 1`, ส่งผลเข้า Telegram) |
| โควตา | 100 โพสต์ API ต่อ 24 ชม. |

## Procedure

### รายงาน IG

1. รัน `--insights` แล้วสรุปเป็นภาษาคน: ผู้ติดตาม, Reels ที่ views สูงสุด, อัตรา like/share
2. เทียบกับยอดของคลิปเดียวกันบนเพจ Facebook ได้ (สกิล `facebook-page-monitor`)
   คลิปที่ IG ดีกว่าเพจคือสัญญาณว่าเนื้อหาแบบนั้นถูกกับ Gen Z
3. บัญชีใหม่: views ช่วงวันแรกเป็น 0 ได้ — Instagram อัปเดตตัวเลขช้า อย่าสรุปว่าพัง

### เติมคิว (เมื่อคิวใกล้หมด หรือผู้ใช้สั่ง)

1. **หาคลิป:** ดึงวิดีโอทั้งหมดของเพจ (`GET /728353493701593/videos?fields=id,description,length,views`
   ไล่ `paging.next` จนสุด) กรองที่มี `sober` ในข้อความ ตัดที่อยู่ใน queue.json แล้วออก
2. **เลือก:** เกณฑ์ที่ผู้ใช้กำหนด (ธ.ค. 2026) = **คลิปที่คนดูเยอะ + คลิปการ์ตูนอธิบาย sober**
   (ตัวการ์ตูนแว่น เสื้อเขียว) ข้อความแยกการ์ตูนไม่ออก ต้องดูภาพปก: `GET /{video_id}/thumbnails`
   แล้วใช้ `vision_analyze` หรือทำภาพรวมปก ยาวไม่เกิน 15 นาที (คลิปเพจส่วนใหญ่ < 2 นาที)
3. **ถอดเสียงก่อนเขียนแคปชัน** — ข้อความบนเพจของหลายคลิปมีแค่ประโยคเดียว เขียนจากชื่ออย่างเดียว
   จะเดาเนื้อหาผิด: โหลด `source` → `ffmpeg -ar 16000 -ac 1` → whisper (`whisper-cli -l th`)
4. **เขียนแคปชัน** ตามแนวด้านล่าง แล้ว **ให้ผู้ใช้ดูทั้งชุดก่อน** — ห้ามเพิ่มเข้าคิวโดยไม่ได้รับ OK
5. เพิ่มต่อท้าย `queue.json` (สลับคลิปคนจริงกับการ์ตูน) → commit → push `fork HEAD:main` = deploy
   cron จะหยิบคลิปถัดไปเองในรอบ 19:00

### แนวแคปชันสำหรับ Gen Z

- บรรทัดแรกคือ hook — คำถาม ประโยคที่โดนใจ หรือคำพูดเด็ดจากคลิป (คนเห็นแค่บรรทัดแรกก่อนกด "เพิ่มเติม")
- เนื้อหา 2–3 บรรทัด ภาษาพูด เป็นกันเอง ไม่สั่งสอน ไม่ใช้คำว่า "ควร/ห้าม" — sober คือทางเลือก ไม่ใช่กฎ
- ปิดด้วยคำถามชวนคอมเมนต์ หรือชวนแท็กเพื่อน
- อีโมจิพอประมาณ 3–6 ตัว
- แฮชแท็ก ~7 อัน: หลัก `#sober #ไม่ดื่มก็ได้ #genz #civicspace` + 3 อันตามเนื้อหา
  (`#soberlife #soberchallenge #สุขภาพจิต #peerpressure` ฯลฯ)
- ห้ามแต่งข้อเท็จจริงที่คลิปไม่ได้พูด ห้ามใส่ชื่อจริงคนในคลิปถ้าคลิปไม่ได้ขึ้นชื่อ

## Pitfalls

- **ไฟล์ดิบจากเพจโดน IG ปฏิเสธ (error `2207076`)** — เสียง HE-AAC 44.1kHz และไม่มี faststart
  ถ้าส่ง `video_url` ให้ IG ดึงเอง สคริปต์จึงแปลงเสียงเป็น AAC-LC 48kHz + faststart แล้วอัปโหลดตรง
  แบบ resumable (`rupload.facebook.com`) อย่าเปลี่ยนกลับไปใช้ `video_url`
- **อัปโหลดไม่ผ่าน `ProcessingFailedError` (retriable false)** เกิดแบบสุ่มฝั่ง rupload: ไฟล์และแคปชัน
  เดียวกันล้มแล้วผ่านเมื่อลองใหม่ สคริปต์สร้าง container ใหม่แล้วลองซ้ำเอง 5 รอบ ไม่ต้องแปลงไฟล์
  บางคลิป (เช่น Darecation 86 วิ 25MB) ล้มเกือบทุกรอบ: ถ้าครบ 5 รอบยังไม่ผ่าน สคริปต์เลื่อนคลิปนั้นไป
  ท้ายคิว (นับไว้ใน `$HERMES_HOME/instagram_reels_failed.json`) แล้วลงคลิปถัดไปแทนในรอบเดียวกัน
- **ไฟล์ posted แยกตามเครื่อง** — ถ้าลงจาก Mac ด้วย `--post` ต้องอัปเดต
  `/opt/hermes-data/instagram_reels_posted.json` บน VM ด้วย ไม่งั้น cron จะลงคลิปนั้นซ้ำ
  ปกติให้ cron บน VM เป็นตัวลงเพียงที่เดียว
- **token ไม่มี `instagram_basic`** → Meta ไม่ตอบช่อง `instagram_business_account` เลย (ไม่ error)
  ดูเหมือน IG ยังไม่ได้ผูก — เช็ค scope ด้วย `debug_token` ก่อนสรุป
- **"เพิ่ม IG เข้า Business portfolio" ≠ ผูกกับเพจ** ต้องกด "เชื่อมต่อ Instagram" ที่หน้าเพจ
  ใน Business Suite อีกขั้น (ต้องล็อกอิน IG — ให้ผู้ใช้ทำเอง)
- **คลิปถูกลบจากเพจ** → `source` ว่าง สคริปต์หยุดพร้อมข้อความ คลิปนั้นยังค้างหัวคิว
  ทุกวันจะ fail ซ้ำจนกว่าจะเอาออกจาก `queue.json`
- metric `plays` ถูกถอดแล้ว ใช้ `views` แทน

## Verification

- `--status` แสดง ✓ พร้อมลิงก์ `instagram.com/reel/...` และเปิดลิงก์แล้วเห็นคลิปกับแคปชัน
- หลัง 19:00 มีข้อความ "📸 IG @civicspace.th" ใน Telegram; บน VM ดูได้ด้วย
  `docker exec -u 10000 hermes hermes cron list` (Last run ของ `ig-reel-daily` ต้องเป็น `ok`)
