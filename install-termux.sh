#!/data/data/com.termux/files/usr/bin/bash
set -e
cd "$(dirname "$0")"
pkg update -y
pkg install -y proot-distro git
if ! proot-distro list | grep -q '^  debian'; then
  proot-distro install debian
fi
echo
echo "Debian userspace installed."
echo "Now run: bash setup-debian.sh"
