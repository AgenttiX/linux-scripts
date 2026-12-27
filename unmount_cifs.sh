#!/usr/bin/env bash
set -eu

# https://www.commandlinefu.com/commands/view/10958/unmount-all-cifs-drives

if [ "${EUID}" -ne 0 ]; then
   echo "This script should be run as root."
   exit 1
fi

while IFS= read -r DRIVE; do
  echo "Unmounting ${DRIVE}"
  # Fall back to a lazy unmount if the share is busy or unreachable.
  umount "${DRIVE}" || umount -l "${DRIVE}"
done < <(mount -lt cifs | sed 's/.*on \(\/.\+\) type.*/\1/')
echo "All CIFS network shares are now unmounted."
