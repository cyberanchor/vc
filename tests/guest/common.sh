# sourced by the guest-side test scripts (they run as root inside the live ISO)
# dev SERIAL -> /dev/NAME of the disk with that serial
dev() { lsblk -dno NAME,SERIAL | awk -v s="$1" '$2==s{print "/dev/"$1; exit}'; }
PW='Test-Passphrase-For-Disks-2026'
