#!/usr/bin/env python3
"""Steps 4 + 5: COPY (never move) the media Momer sent into ~/Momer-media/{images,videos,audio}/YYYY-MM/
and compare the totals with the chat export (1,778 images / 287 videos / 3,730 audio).

Input: the JSON written by `wtsexporter -i ... -j momer.json` and the extracted media folder
(AppDomainGroup-group.net.whatsapp.WhatsApp.shared). Nothing is deleted or uploaded.

  python3 04_sort_momer_media.py --json ~/wa-export/momer.json \
      --media ~/wa-export/AppDomainGroup-group.net.whatsapp.WhatsApp.shared --number 2526xxxxxxx --dry-run
  (drop --dry-run to copy)
"""
import argparse, csv, datetime as dt, json, os, shutil, sys
from collections import Counter, defaultdict

EXPECTED = {"images": 1778, "videos": 287, "audio": 3730}
# iOS ZWAMESSAGE.ZMESSAGETYPE codes (used only to count media messages whose file is absent)
TYPE_BY_CODE = {1: "images", 2: "videos", 3: "audio", 11: "videos"}  # 11 = GIF (stored as mp4)
MISSING_MARK = "The media is missing"


def kind_of(msg):
    """Classify a message that has a file on disk. Returns bucket or None."""
    if not msg.get("media") or msg.get("meta"):
        return None
    if msg.get("sticker"):
        return "stickers"
    mime = msg.get("mime") or ""
    if mime.startswith("image/"):
        return "images"
    if mime.startswith("video/"):
        return "videos"
    if mime.startswith("audio/"):
        return "audio"
    if mime == "text/x-vcard":
        return None
    return "other"


def month_of(msg):
    ts = msg.get("timestamp")
    if isinstance(ts, (int, float)) and ts > 0:
        return dt.datetime.fromtimestamp(ts).strftime("%Y-%m")   # Mac local time, like the chat export
    return "unknown-date"


def pick_chat(data, number):
    chats = data if isinstance(data, dict) else {}
    hits = {jid: c for jid, c in chats.items() if number in jid and "@g.us" not in jid}
    if not hits:
        print(f"No 1:1 chat whose JID contains {number}. JIDs in file: {list(chats)[:20]}", file=sys.stderr)
        sys.exit(1)
    if len(hits) > 1:
        print(f"More than one chat matches {number}: {list(hits)}", file=sys.stderr)
        sys.exit(1)
    (jid, chat), = hits.items()
    return jid, chat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", required=True)
    ap.add_argument("--media", required=True, help="extracted AppDomainGroup-group.net.whatsapp.WhatsApp.shared folder")
    ap.add_argument("--number", required=True, help="Momer's number, digits only")
    ap.add_argument("--dest", default=os.path.expanduser("~/Momer-media"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    with open(a.json, encoding="utf-8") as f:
        data = json.load(f)
    jid, chat = pick_chat(data, a.number)
    msgs = chat.get("messages", {})
    print(f"Chat: {chat.get('name')!r}  JID: {jid}  messages: {len(msgs)}")

    present = Counter(); copied = Counter(); skipped_same = Counter()
    missing_file = Counter(); never_downloaded = Counter(); not_in_db = Counter()
    per_month = defaultdict(Counter); log = []
    os.makedirs(a.dest, exist_ok=True) if not a.dry_run else None

    for mid, m in msgs.items():
        if m.get("from_me"):
            continue                                   # only what Momer sent
        code = m.get("message_type")
        bucket_by_code = TYPE_BY_CODE.get(code)
        if m.get("media") and m.get("data") == MISSING_MARK:
            missing_file[bucket_by_code or "other"] += 1      # DB row + path, but file not in backup
            continue
        kind = kind_of(m)
        if kind is None:
            if bucket_by_code and not m.get("media"):
                never_downloaded[bucket_by_code] += 1          # media message with no local path at all
            continue
        if kind not in EXPECTED:                                # stickers / documents are reported, not copied
            present[kind] += 1
            continue
        src = os.path.join(a.media, m["data"])
        if not os.path.isfile(src):
            missing_file[kind] += 1
            continue
        present[kind] += 1
        month = month_of(m); per_month[kind][month] += 1
        ddir = os.path.join(a.dest, kind, month)
        base = os.path.basename(src)
        stamp = dt.datetime.fromtimestamp(m["timestamp"]).strftime("%Y-%m-%d_%H-%M-%S") if m.get("timestamp") else "nodate"
        dst = os.path.join(ddir, f"{stamp}_{base}")
        if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src):
            skipped_same[kind] += 1
        else:
            if os.path.exists(dst):                             # same name, different content
                root, ext = os.path.splitext(dst); dst = f"{root}_{mid}{ext}"
            if not a.dry_run:
                os.makedirs(ddir, exist_ok=True)
                shutil.copy2(src, dst)                          # copy, keep timestamps; source untouched
            copied[kind] += 1
        log.append((mid, kind, month, m.get("mime"), src, dst))

    for k in EXPECTED:
        not_in_db[k] = max(0, EXPECTED[k] - present[k] - missing_file[k] - never_downloaded[k])

    print("\n{:8} {:>9} {:>8} {:>8} {:>8} {:>11} {:>10}".format(
        "type", "expected", "copied", "already", "no file", "not downl.", "not in DB"))
    for k in EXPECTED:
        print("{:8} {:>9} {:>8} {:>8} {:>8} {:>11} {:>10}".format(
            k, EXPECTED[k], copied[k], skipped_same[k], missing_file[k], never_downloaded[k], not_in_db[k]))
    for k in ("stickers", "other"):
        if present[k]:
            print(f"{k:8} {present[k]} (listed, not copied)")
    print("\n  copied      = files written now (dry run: would be written)")
    print("  already     = identical file already in ~/Momer-media, skipped")
    print("  no file     = message exists in the backup DB but the media file is not in the backup")
    print("  not downl.  = media message with no local file path (never downloaded on the iPhone)")
    print("  not in DB   = expected by the chat export but no such message row in this backup (deleted/older than the DB)")

    print("\nPer month (files present):")
    months = sorted({mo for c in per_month.values() for mo in c})
    for mo in months:
        print(f"  {mo}  images {per_month['images'][mo]:5}  videos {per_month['videos'][mo]:4}  audio {per_month['audio'][mo]:5}")

    if not a.dry_run:
        with open(os.path.join(a.dest, "copy_log.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["message_id", "type", "month", "mime", "source", "destination"]); w.writerows(log)
        print(f"\nLog: {os.path.join(a.dest, 'copy_log.csv')}")
    else:
        print("\nDRY RUN - nothing copied. Re-run without --dry-run to copy.")


if __name__ == "__main__":
    main()
