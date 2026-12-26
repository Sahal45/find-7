#!/bin/bash
# Step 1 - READ-ONLY pre-flight for recovering Momer's media. Changes nothing.
# Run in Terminal on the Mac:  bash 01_check_mac.sh
set -u
BK="$HOME/Library/Application Support/MobileSync/Backup"
WA="$HOME/Library/Group Containers/group.net.whatsapp.WhatsApp.shared"
WAID="7c7fba66680ef796b916b067077cc246adacf01d"   # hashed name of WhatsApp ChatStorage.sqlite inside an unencrypted backup

plist() { plutil -extract "$2" raw -o - "$1" 2>/dev/null || plutil -p "$1" 2>/dev/null | grep -F "\"$2\"" | sed 's/.*=> //'; }

echo "== macOS / disk =="
sw_vers 2>/dev/null | tr '\n' ' '; echo
df -h "$HOME" | awk 'NR<=2'
echo

echo "== iPhone backups in $BK =="
if [ ! -d "$BK" ]; then
  echo "RESULT: no MobileSync/Backup folder -> no local iPhone backup on this Mac."
elif ! ls "$BK" >/dev/null 2>&1; then
  echo "BLOCKED: macOS refused to read $BK (Operation not permitted)."
  echo "        Grant Full Disk Access to the app running this (see README, section 'Full Disk Access')."
else
  found=0
  for d in "$BK"/*/; do
    [ -d "$d" ] || continue; found=1
    echo "Backup folder : $d"
    echo "  Device       : $(plist "$d/Info.plist" 'Device Name')  (iOS $(plist "$d/Info.plist" 'Product Version'))"
    echo "  Last backup  : $(plist "$d/Info.plist" 'Last Backup Date')"
    echo "  Snapshot     : $(plist "$d/Status.plist" 'Date')  state=$(plist "$d/Status.plist" 'SnapshotState')  full=$(plist "$d/Status.plist" 'IsFullBackup')"
    echo "  Encrypted    : $(plist "$d/Manifest.plist" 'IsEncrypted')"
    echo "  Size on disk : $(du -sh "$d" 2>/dev/null | cut -f1)"
    if [ -f "$d/${WAID:0:2}/$WAID" ]; then
      echo "  WhatsApp DB  : present (unencrypted layout), $(du -h "$d/${WAID:0:2}/$WAID" | cut -f1)"
    else
      echo "  WhatsApp DB  : not visible by hash (normal for an encrypted backup; otherwise WhatsApp data may be absent)"
    fi
    echo
  done
  [ $found = 1 ] || echo "RESULT: Backup folder exists but contains no backups."
fi

echo "== WhatsApp for Mac =="
if [ -d /Applications/WhatsApp.app ]; then
  echo "Installed: /Applications/WhatsApp.app  version $(defaults read /Applications/WhatsApp.app/Contents/Info CFBundleShortVersionString 2>/dev/null)"
else
  echo "Not found in /Applications."
fi
if [ -d "$WA" ]; then
  if ls "$WA" >/dev/null 2>&1; then
    echo "Container  : $WA"
    [ -f "$WA/ChatStorage.sqlite" ] && echo "ChatStorage: present ($(du -h "$WA/ChatStorage.sqlite" | cut -f1))" || echo "ChatStorage: not found"
    if [ -d "$WA/Message/Media" ]; then
      echo "Media dir  : $(du -sh "$WA/Message/Media" 2>/dev/null | cut -f1) in $(ls "$WA/Message/Media" | wc -l | tr -d ' ') chat folders"
      echo "Chat folders (JID = phone number):"; ls "$WA/Message/Media" | head -50
    else
      echo "Media dir  : none"
    fi
  else
    echo "BLOCKED: macOS refused to read $WA. Grant Full Disk Access."
  fi
else
  echo "Container  : $WA does not exist (WhatsApp for Mac never ran, or it is the newer Electron build that stores data elsewhere)."
  ls -d "$HOME/Library/Containers/net.whatsapp.WhatsApp" "$HOME/Library/Application Support/WhatsApp" 2>/dev/null | sed 's/^/Other WhatsApp data: /'
fi
echo
echo "== Space estimate =="
echo "Export needs roughly: size of WhatsApp data inside the backup (extraction copy) + Momer's media once more in ~/Momer-media."
echo "Nothing above was modified."
