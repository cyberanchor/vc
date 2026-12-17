# MIT License, (c) 2026 cyberanchor (test helper, see README)
apt-get update -qq && apt-get install -y -qq --no-install-recommends dosfstools exfatprogs >/dev/null 2>&1
for b in mkfs.fat mkfs.exfat; do echo "== $b"; ldd $(command -v $b) | awk "{print \$1,\$3}"; done
cd /usr/sbin && tar -cf /inj/inject.tar mkfs.fat mkfs.exfat 2>&1; ls -l /inj
dpkg -s dosfstools exfatprogs | grep -E "^Package|^Version"
