#!/bin/bash
# Extract kernel, initrd and bootloader configs from the ISO into the work dir (runs in the qemu container).
# usage: prep-iso.sh ISO WORKDIR
set -euo pipefail
iso=$1; w=$2; mkdir -p "$w"; cd "$w"
rm -rf live EFI grub.cfg live.cfg isolinux.cfg
xorriso -osirrox on -indev "$iso" -extract /live "$w/live" -extract /boot/grub/grub.cfg "$w/grub.cfg" \
  -extract /isolinux/live.cfg "$w/live.cfg" -extract /isolinux/isolinux.cfg "$w/isolinux.cfg" -extract /EFI "$w/EFI" >/dev/null 2>&1
ls -l live EFI/boot grub.cfg live.cfg isolinux.cfg
cp live/vmlinuz vmlinuz; cp live/initrd.img initrd.img
# test copies: ONLY console=ttyS0 appended to the kernel lines (+ nothing else)
sed -E 's/^(\s*linux\s.*boot=live.*)$/\1 console=ttyS0,115200/' grub.cfg > grub.test.cfg
sed -E 's/^(\s*append boot=live.*)$/\1 console=ttyS0,115200/' live.cfg > live.test.cfg
rm -f test.iso
xorriso -indev "$iso" -outdev test.iso -boot_image any replay -map grub.test.cfg /boot/grub/grub.cfg -map live.test.cfg /isolinux/live.cfg >/dev/null 2>&1
ls -l test.iso; grep -c ttyS0 grub.test.cfg live.test.cfg
# kernel command lines of the three entries (without the kernel path), for direct-kernel tests
n=0
for name in default toram forensic; do
	n=$((n+1))
	# shellcheck disable=SC2016  # the literal ${iso_path} is what GRUB's config contains
	awk -v n=$n '/^[[:space:]]*linux[[:space:]]/{c++; if(c==n){$1="";$2="";sub(/^ +/,""); print; exit}}' grub.cfg | sed 's/ findiso=\${iso_path}//' > "cmdline.$name"   # GRUB expands the empty variable
	echo "cmdline.$name: $(cat cmdline.$name)"
done
