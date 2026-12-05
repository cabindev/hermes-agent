---
name: instagram-reels
description: "Post CivicSpace page videos as Instagram Reels."
version: 1.0.0
author: cabindev + Hermes Agent
license: MIT
platforms: [macos, linux]
prerequisites:
  commands: [python3, ffmpeg]
metadata:
  hermes:
    tags: [instagram, reels, facebook, civicspace, sober]
    category: social-media
    related_skills: [facebook-page-monitor]
---

# Instagram Reels Skill

ลงคลิปที่เคยโพสต์บนเพจ Facebook CivicSpace ไปเป็น Reels บน Instagram @civicspace.th
ทีละคลิปตามคิวใน `queue.json` ใช้กับงาน #sober ที่สื่อสารกับวัยรุ่น Gen Z
ไม่เลือกคลิปเองและไม่เขียนแคปชันเอง — คิวและแคปชันคนเป็นผู้กำหนด

## When to Use

- "ลงคลิปถัดไปใน IG" / "IG ลงอะไรไปแล้วบ้าง"
- งาน cron รายวันที่ลง Reels วันละคลิป
- เพิ่มคลิปใหม่เข้าคิว (แก้ `queue.json` แล้ว deploy)

## Prerequisites

- `FACEBOOK_SYSTEM_TOKEN` ใน `.env` ของ Hermes — token ของ system user `hermes-insights`
  ต้องมีสิทธิ์ `instagram_basic` และ `instagram_content_publish`
- บัญชี IG ต้องเป็นบัญชีธุรกิจและผูกกับเพจ CivicSpace แล้ว
- มีคำสั่ง `ffmpeg`

## How to Run

ใช้ `terminal` รันสคริปต์ข้าง SKILL.md นี้:

```bash
SCRIPT=$(ls /opt/hermes/skills/social-media/instagram-reels/ig_reels.py \
            ~/.hermes/skills/instagram-reels/ig_reels.py 2>/dev/null | head -1)
python3 "$SCRIPT" --dry-run     # ดูคิวที่ยังไม่ได้ลง พร้อมแคปชัน
python3 "$SCRIPT" --post 1      # ลงคลิปถัดไป 1 คลิป
python3 "$SCRIPT" --status      # ดูว่าลงอะไรไปแล้ว พร้อมลิงก์
```

## Quick Reference

| ไฟล์ | หน้าที่ |
|---|---|
| `queue.json` | คิว `{fb_video_id, title, caption}` เรียงตามลำดับที่จะลง |
| `$HERMES_HOME/instagram_reels_posted.json` | คลิปที่ลงแล้ว — กันลงซ้ำ |

## Procedure

1. สคริปต์แลก system token เป็น page token แล้วหา IG account จากเพจ
2. ขอ URL ไฟล์ต้นฉบับของคลิปจาก Graph (`source`) แล้วโหลดมา
3. แปลงเสียงเป็น AAC-LC 48kHz + `faststart` ด้วย `ffmpeg` (ภาพไม่แตะ)
4. สร้าง container แบบ REELS (resumable) อัปโหลดไฟล์ไป `rupload.facebook.com`
5. รอ `status_code = FINISHED` แล้ว `media_publish` จดผลลงไฟล์ posted

## Pitfalls

- ไฟล์ดิบจากเพจใช้ HE-AAC และไม่มี faststart — ถ้าส่ง `video_url` ให้ IG ดึงเอง
  จะได้ error `2207076` จึงต้องแปลงก่อนแล้วอัปโหลดตรง
- ถ้า token ไม่มี `instagram_basic` Meta จะไม่ตอบช่อง `instagram_business_account` เลย
  (ไม่ error) ดูเหมือนยังไม่ได้ผูก IG
- ไฟล์ posted อยู่ใน `$HERMES_HOME` แยกตามเครื่อง ถ้าลงจากเครื่องหนึ่งแล้วย้ายไปรันอีกเครื่อง
  ต้องคัดลอกไฟล์นี้ตามไปด้วย ไม่งั้นจะลงซ้ำ
- โควตา API 100 โพสต์ต่อ 24 ชม.

## Verification

`--status` ต้องแสดง ✓ พร้อมลิงก์ `instagram.com/reel/...` และเปิดลิงก์แล้วเห็นคลิปกับแคปชัน
