#!/bin/bash
# Step 3 - set up whatsapp-chat-exporter in its own venv and export ONLY the Momer chat from the iPhone backup.
# Usage (Terminal on the Mac):
#   BACKUP="$HOME/Library/Application Support/MobileSync/Backup/<UDID>" NUMBER=<digits> bash 03_export.sh
# NUMBER = Momer's number with country code, digits only (e.g. 2526xxxxxxx). It is only used as a filter.
# The backup folder is only READ. Extracted files land in ~/wa-export (not hidden, so Remote Control can serve it).
set -euo pipefail
: "${BACKUP:?Set BACKUP=<path to the backup folder>}"
: "${NUMBER:?Set NUMBER=<Momer phone number, digits only>}"
[ -f "$BACKUP/Manifest.plist" ] || { echo "No Manifest.plist in $BACKUP - not a backup folder"; exit 1; }

WORK="$HOME/wa-export"; mkdir -p "$WORK"; cd "$WORK"

if [ ! -x "$HOME/wa/bin/python" ]; then python3 -m venv "$HOME/wa"; fi
# shellcheck disable=SC1091
source "$HOME/wa/bin/activate"
pip install -q --upgrade pip whatsapp-chat-exporter
wtsexporter --help >/dev/null && echo "wtsexporter $(wtsexporter --no-banner --help | tail -1 | grep -o 'Exporter: [0-9.]*')"

ENC=$(plutil -extract IsEncrypted raw -o - "$BACKUP/Manifest.plist" 2>/dev/null || echo unknown)
echo "Backup encrypted: $ENC"
if [ "$ENC" = "true" ]; then
  if ! python -c "import iphone_backup_decrypt" 2>/dev/null; then
    cat <<MSG
The backup is encrypted. wtsexporter needs one extra package to decrypt it:
    pip install git+https://github.com/KnugiHK/iphone_backup_decrypt
(needs git = Xcode Command Line Tools). It is NOT installed. Decide, then install it inside ~/wa and re-run.
MSG
    exit 2
  fi
  echo "You will be prompted 'Enter the password for the backup:' - type it yourself; it is not stored."
fi

# -o . + default media dir in cwd => media is extracted once, not copied a second time.
wtsexporter -i -b "$BACKUP" --include "$NUMBER" --no-html -j momer.json -o . --no-banner
echo
echo "Done. Result: $WORK/momer.json ; media tree: $WORK/AppDomainGroup-group.net.whatsapp.WhatsApp.shared/Message/Media"
echo "Next: python3 04_sort_momer_media.py --json $WORK/momer.json --media $WORK/AppDomainGroup-group.net.whatsapp.WhatsApp.shared --number $NUMBER --dry-run"
