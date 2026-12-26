# Recover Momer's WhatsApp media onto this Mac

Everything runs locally. Nothing is uploaded. The iPhone backup is only read.

## Order of work

| Step | What | How |
|---|---|---|
| 1 | Read-only check: backup present / date / encrypted, WhatsApp for Mac, free space | `bash 01_check_mac.sh` |
| 2 | No recent backup -> make one (Finder) | section below |
| 3 | Install exporter in `~/wa`, export only the Momer chat | `BACKUP="..." NUMBER=<digits> bash 03_export.sh` |
| 4 | Copy (never move) Momer's files into `~/Momer-media/{images,videos,audio}/YYYY-MM/` | `python3 04_sort_momer_media.py ... --dry-run`, then without `--dry-run` |
| 5 | Compare with 1,778 images / 287 videos / 3,730 audio | printed by step 4 |

## Full Disk Access (if step 1 says BLOCKED)

`~/Library/Application Support/MobileSync/Backup` is protected by macOS. The app that runs the commands needs Full Disk Access:

1. Apple menu -> System Settings -> Privacy & Security -> Full Disk Access.
2. Click **+**, pick the app (Claude.app, and Terminal.app if you also run commands there), toggle it on.
3. Quit and reopen that app. Re-run `bash 01_check_mac.sh`.

## Step 2: make a local iPhone backup in Finder (does not touch existing backups)

1. Connect the iPhone by cable, unlock it, tap **Trust** if asked.
2. Finder -> the iPhone in the sidebar -> **General** tab.
3. Select **Back up all of the data on your iPhone to this Mac**.
4. **Encrypt local backup**: either is fine for WhatsApp.
   Unencrypted = simplest. Encrypted = one extra Python package (step 3 stops and tells you before installing it) and you type the backup password yourself when prompted.
5. Click **Back Up Now**. Wait for the progress bar to finish, then run `bash 01_check_mac.sh` again.
   Finder keeps one folder per device and updates it in place. Do not delete anything under MobileSync/Backup.

WhatsApp-specific: on the iPhone, **WhatsApp -> Settings -> Chats -> Chat Backup -> End-to-end encrypted backup** must be **off**, otherwise the iPhone backup does not contain WhatsApp's database (WhatsApp's own setting, unrelated to the Finder encryption checkbox).
Only media that was actually downloaded on the phone is in the backup. "Tap to download" placeholders must be downloaded first.

## Step 3 details

```bash
python3 -m venv ~/wa && source ~/wa/bin/activate && pip install whatsapp-chat-exporter
wtsexporter --help
mkdir -p ~/wa-export && cd ~/wa-export
wtsexporter -i -b "$HOME/Library/Application Support/MobileSync/Backup/<UDID>" --include <number> --no-html -j momer.json -o .
```

* `--include` matches the phone number inside the chat JID (digits with country code, no `+`, no spaces).
* Media extraction copies the whole WhatsApp domain of the backup (all chats) into `~/wa-export/AppDomainGroup-group.net.whatsapp.WhatsApp.shared/`. Only the JSON is limited to Momer. Budget that much free space. `~/wa-export` is a copy and can be removed afterwards.
* Encrypted backup: the exporter needs `iphone_backup_decrypt` (`pip install git+https://github.com/KnugiHK/iphone_backup_decrypt`, needs git / Xcode Command Line Tools). `03_export.sh` exits with code 2 before installing anything so you can decide. The exporter then prompts for the backup password in Terminal; you type it.

## Second source: WhatsApp for Mac

If WhatsApp for Mac holds the chat history, the same exporter reads it directly, no iPhone backup needed:

```bash
WA="$HOME/Library/Group Containers/group.net.whatsapp.WhatsApp.shared"
wtsexporter -i -d "$WA/ChatStorage.sqlite" -w "$WA/ContactsV2.sqlite" -m "$WA" --include <number> --no-html -j momer_mac.json -o ~/wa-export-mac
python3 04_sort_momer_media.py --json ~/wa-export-mac/momer_mac.json --media "$WA" --number <number> --dry-run
```

`04_sort_momer_media.py` skips files already present with identical size, so both sources can feed the same `~/Momer-media`.

## How the step 5 report reads

* **copied / already**: files now in `~/Momer-media`.
* **no file**: message row exists, media file not in the backup (deleted from the phone or cleaned by "Manage storage").
* **not downl.**: media message that was never downloaded on the phone.
* **not in DB**: counted by the chat export, but this backup's database has no such message (older than the DB, deleted history, or a different phone/account).
