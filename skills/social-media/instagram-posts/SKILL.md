---
name: instagram-posts
description: "Post SOBER SPACE designs to Instagram, one a day."
version: 1.0.0
author: cabindev + Hermes Agent
license: MIT
platforms: [macos, linux]
prerequisites:
  commands: [python3]
metadata:
  hermes:
    tags: [instagram, civicspace, sober, genz, design]
    category: social-media
    related_skills: [instagram-reels]
---

# Instagram Posts Skill

ลงภาพนิ่งชุด SOBER SPACE (โปสเตอร์ CAT CREW, ภาพกิจกรรม, เสื้อสกรีนคำคม) บน Instagram
**@civicspace.th** วันละ 1 ชิ้นตามปฏิทินใน `queue.json` (ชิ้นที่เนื้อหาเป็นตอนเช้าลง 07:30 น. ที่เหลือ 17:30 น.) และรายงานยอด
แยกจากสกิล `instagram-reels` ที่ลงคลิปจากเพจตอน 19:00 — สกิลนี้ไม่ออกแบบภาพ ไม่ตอบ DM ไม่ยิงโฆษณา

## When to Use

- "IG โพสต์ภาพอะไรไปแล้ว" / "พรุ่งนี้ลงชิ้นไหน" / "ปฏิทินโพสต์" → `--status`
- "ภาพไหนคนชอบ" / "สรุปยอด IG ภาพนิ่ง" → `--insights`
- "เพิ่มงานใหม่เข้าคิว IG" / "เลื่อนวันโพสต์" → Procedure: เติมหรือแก้ปฏิทิน
- ข้อความเตือนจาก cron `ig-post-daily` ว่าลงไม่สำเร็จ → Pitfalls

## Prerequisites

- `FACEBOOK_SYSTEM_TOKEN` ใน `.env` ของ Hermes (token เดียวกับ `instagram-reels`) ต้องมีสิทธิ์
  `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`
- IG business account `17841480849735115` ผูกกับเพจ CivicSpace `728353493701593`
- repo fork `cabindev/hermes-agent` ต้องเป็น public: Instagram ดึงภาพจาก raw.githubusercontent.com

## How to Run

ใช้ `terminal` รันสคริปต์ข้าง SKILL.md นี้:

```bash
SCRIPT=$(ls /opt/hermes/skills/social-media/instagram-posts/ig_posts.py \
            ~/.hermes/skills/instagram-posts/ig_posts.py 2>/dev/null | head -1)
python3 "$SCRIPT" --status       # ปฏิทินทั้งหมด ลงแล้วมีลิงก์
python3 "$SCRIPT" --dry-run      # ชิ้นที่รอลง + แคปชัน + เช็กว่าภาพเปิดได้
python3 "$SCRIPT" --insights     # reach/likes/saved/shares ต่อชิ้น (JSON)
python3 "$SCRIPT" --post-due --slot morning   # ลงชิ้นเช้าของวันนี้ — ปกติปล่อยให้ cron ทำ
python3 "$SCRIPT" --post-due                  # รอบเย็น (slot ไม่ใส่ = evening)
python3 "$SCRIPT" --post-id ID   # ลงชิ้นที่ระบุทันที (เฉพาะเมื่อผู้ใช้สั่ง)
```

## Quick Reference

| สิ่ง | อยู่ที่ |
|---|---|
| ปฏิทิน `{id, date, image, title, caption}` | `queue.json` ข้างสคริปต์ |
| ภาพที่ลงจริง (JPEG 1080x1350) | `designs/<date>_<id>.jpg` ข้างสคริปต์ |
| ที่ลงแล้ว (กันลงซ้ำ) | `$HERMES_HOME/instagram_posts_posted.json` — VM: `/opt/hermes-data/…` |
| งานรายวัน | VM cron `ig-post-daily` · `30 10 * * *` UTC = **17:30 น.** · no-agent |
| รอบเช้า | VM cron `ig-post-morning` · `30 0 * * *` UTC = **07:30 น.** · ชิ้นที่ `"slot": "morning"` |
| สคริปต์ที่ cron เรียก | `/opt/data/scripts/ig_post_daily.py` → ผลเข้า Telegram |
| ต้นฉบับดีไซน์ (PSD, 3:4) | `~/Creative Cloud Files/SOBER SPACE/IG/` และ `~/Documents/CivicSpace/SOBER SPACE IG/` บน Mac |

## Procedure

### รายงานผล

1. รัน `--insights` แล้วสรุปเป็นภาษาคน: ชิ้นที่ `saved` และ `shares` สูงสุดคือแนวที่ Gen Z ชอบจริง
   (likes อย่างเดียวบอกได้น้อย) แยกตามแนว: CAT CREW / ภาพกิจกรรม / เสื้อสกรีน / ตัวหนังสือล้วน
2. เสนอว่าควรทำแนวไหนเพิ่มในชุดถัดไป

### เติมหรือแก้ปฏิทิน

1. ภาพใหม่: แปลงเป็น JPEG 1080x1350 (4:5) วางใน `designs/` ชื่อ `<date>_<id>.jpg`
2. เพิ่มรายการใน `queue.json` เรียงตามวัน วันละ 1 ชิ้น `id` ห้ามซ้ำกับของเดิม
   สลับแนวทุกวัน (ภาพเต็ม → พื้นเหลือง → แมว → ตัวหนังสือ) อย่าลงแนวเดียวติดกัน
3. ให้ผู้ใช้ดูภาพและแคปชันทั้งชุดก่อน — ห้ามเพิ่มเข้าคิวโดยไม่ได้รับ OK
4. commit แล้ว push `fork HEAD:main` = deploy ภาพต้องขึ้น main ก่อนถึงวันลง
5. รัน `--dry-run` บน VM ให้ทุกชิ้นขึ้น "ภาพพร้อม"

### แนวแคปชัน

- สั้น พิมพ์เล็กได้ เป็นกันเอง ไม่สั่งสอน ไม่ใช้คำว่า "ควร/ห้าม"
- คำถามท้ายแคปชันเป็นแค่การชวนคุย ไม่บังคับ ไม่ต้องมีทุกโพสต์
- ปิดด้วย `#sober #choosesoberdomore` + แท็กตามเนื้อหา 1–2 อัน
- แท็กร้านหรือสถานที่จริงที่อยู่ในภาพ (เช่น Memories Surf House, Freebird Paddle Co.)

## Pitfalls

- **สัดส่วน 3:4 (1080x1440) API ไม่รับ** ต้องอยู่ระหว่าง 4:5 ถึง 1.91:1 ต้นฉบับดีไซน์เป็น 3:4
  ภาพสำหรับลงจึงเป็นชุด 4:5 แยก (`_4x5/` ในโฟลเดอร์ดีไซน์)
- **รับเฉพาะ JPEG** ส่ง PNG แล้ว container จะ error
- **ภาพยังไม่ขึ้น main** → `--post-due` หยุดพร้อมข้อความ "เปิดภาพไม่ได้" ชิ้นนั้นค้างไว้
  และจะลงในวันถัดไปที่ไม่มีชิ้นของวันนั้น
- **GitHub ตอบ 429 กับ IP ของ VM** (raw.githubusercontent จำกัด IP คลาวด์ร่วม) `--dry-run` บน VM จึงขึ้น
  "เช็กไม่ได้ตอนนี้" ได้ ไม่ได้แปลว่าภาพหาย สคริปต์หยุดเฉพาะเมื่อ 404 และลองสร้าง container ซ้ำ 3 รอบ ห่าง 90 วินาที
- **ไฟล์ posted แยกตามเครื่อง** ให้ cron บน VM เป็นตัวลงเพียงที่เดียว ถ้าลงจากที่อื่นต้องอัปเดตไฟล์บน VM ด้วย
- **โฟลเดอร์ชื่อ `images/` ถูก `.gitignore` ของ repo ข้าม** ภาพจะไม่ขึ้น GitHub และ Instagram ดึงไม่ได้ จึงใช้ `designs/`
- **ภาพจาก AI**: ตรวจทุกครั้งว่าไม่มีขวด แก้ว หรือกระป๋องเหล้าเบียร์ติดมาในฉาก และตัวสะกดบนเสื้อถูก
  (เจอแล้วกับภาพปีใหม่ชุดแรก)

## Verification

- `--status` แสดง ✓ พร้อมลิงก์ `instagram.com/p/...` ของวันนี้ หลัง 17:30
- Telegram ได้ข้อความ "🖼️ IG @civicspace.th" · บน VM: `docker exec -u 10000 hermes hermes cron list`
  (Last run ของ `ig-post-daily` เป็น `ok`)
