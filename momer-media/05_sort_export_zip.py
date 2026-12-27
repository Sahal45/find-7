#!/usr/bin/env python3
"""Sort a WhatsApp "Export Chat" zip (exported WITH media) into ~/Momer-media/{images,videos,audio}/YYYY-MM/.
Only files attached to lines sent by the chosen sender are copied. The zip is only read. Nothing is moved or deleted.

  python3 05_sort_export_zip.py --zip ~/Downloads/WhatsApp_Chat_-_Momer.zip --sender Momer --dry-run
"""
import argparse, csv, datetime as dt, os, re, shutil, sys, zipfile
from collections import Counter, defaultdict

EXPECTED = {"images": 1778, "videos": 287, "audio": 3730}
IMG = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".gif"}
VID = {".mp4", ".mov", ".3gp", ".m4v"}
AUD = {".opus", ".m4a", ".aac", ".ogg", ".mp3", ".wav", ".caf"}
LINE = re.compile(r"^\u200e?\[(\d{1,2})/(\d{1,2})/(\d{2,4}),\s*(\d{1,2}:\d{2}(?::\d{2})?)\]\s*([^:]+?):\s*(.*)$")
ATTACH = re.compile(r"<attached:\s*([^>]+)>")
OMIT = re.compile(r"\b(image|video|audio|GIF|sticker|document) omitted")


def bucket(name):
    ext = os.path.splitext(name)[1].lower()
    up = name.upper()
    if "STICKER" in up or ext == ".webp":
        return "stickers"
    if ext in IMG or "PHOTO" in up:
        return "images"
    if ext in VID or "VIDEO" in up:
        return "videos"
    if ext in AUD or "AUDIO" in up or "PTT" in up:
        return "audio"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--sender", default="Momer")
    ap.add_argument("--dest", default=os.path.expanduser("~/Momer-media"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    zf = zipfile.ZipFile(a.zip)
    names = {os.path.basename(n): n for n in zf.namelist() if not n.endswith("/")}
    chat = next((n for n in zf.namelist() if n.endswith(".txt")), None)
    if not chat:
        sys.exit("No _chat.txt in zip")
    text = zf.read(chat).decode("utf-8", "replace")

    copied = Counter(); already = Counter(); referenced = Counter(); omitted = Counter(); listed_not_copied = Counter()
    per_month = defaultdict(Counter); log = []; cur_sender = None; cur_month = "unknown"
    for raw in text.splitlines():
        m = LINE.match(raw.strip("\r"))
        if m:
            d, mo, y, _t, sender, body = m.groups()
            y = int(y); y = y + 2000 if y < 100 else y
            cur_sender, cur_month = sender.strip("\u200e ").strip(), f"{y:04d}-{int(mo):02d}"
        else:
            body = raw
        if cur_sender != a.sender:
            continue
        om = OMIT.search(body)
        if om:
            omitted[om.group(1)] += 1
        for fname in ATTACH.findall(body):
            fname = fname.strip("\u200e ").strip()
            b = bucket(fname)
            referenced[b] += 1
            if b not in EXPECTED:
                listed_not_copied[b] += 1
                continue
            member = names.get(fname)
            if not member:
                referenced[b + "_missing_in_zip"] += 1
                continue
            per_month[b][cur_month] += 1
            ddir = os.path.join(a.dest, b, cur_month); dst = os.path.join(ddir, fname)
            size = zf.getinfo(member).file_size
            if os.path.exists(dst) and os.path.getsize(dst) == size:
                already[b] += 1
            else:
                if not a.dry_run:
                    os.makedirs(ddir, exist_ok=True)
                    with zf.open(member) as src, open(dst, "wb") as out:
                        shutil.copyfileobj(src, out)
                    ts = dt.datetime(*zf.getinfo(member).date_time).timestamp()
                    os.utime(dst, (ts, ts))
                copied[b] += 1
            log.append((cur_month, b, fname, dst))

    print(f"Zip: {a.zip}\nSender: {a.sender}\n")
    print("{:8} {:>9} {:>8} {:>8} {:>14} {:>16}".format("type", "expected", "copied", "already", "in zip total", "'omitted' lines"))
    omap = {"images": omitted["image"], "videos": omitted["video"], "audio": omitted["audio"]}
    for k in EXPECTED:
        print("{:8} {:>9} {:>8} {:>8} {:>14} {:>16}".format(k, EXPECTED[k], copied[k], already[k], copied[k] + already[k], omap[k]))
    if omitted["GIF"] or omitted["sticker"] or omitted["document"]:
        print(f"also omitted: GIF {omitted['GIF']}, stickers {omitted['sticker']}, documents {omitted['document']} (GIFs are copied under videos when present)")
    if listed_not_copied:
        print("not copied (stickers/documents/other):", dict(listed_not_copied))
    miss = {k: v for k, v in referenced.items() if k.endswith("_missing_in_zip")}
    if miss:
        print("referenced in text but absent from zip:", miss)
    print("\n'omitted' lines = media messages the export mentions but did NOT include (WhatsApp limit or export without media).")
    print("\nPer month:")
    for mo in sorted({x for c in per_month.values() for x in c}):
        print(f"  {mo}  images {per_month['images'][mo]:5}  videos {per_month['videos'][mo]:4}  audio {per_month['audio'][mo]:5}")
    if a.dry_run:
        print("\nDRY RUN - nothing copied.")
    else:
        os.makedirs(a.dest, exist_ok=True)
        with open(os.path.join(a.dest, "export_zip_log.csv"), "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(log)
        print(f"\nCopied into {a.dest}")


if __name__ == "__main__":
    main()
