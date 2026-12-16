#!/bin/bash
# 4i: smartctl/hdparm/nvme on SATA (AHCI ide-hd) and NVMe; diskaudit sanity
. /root/t/common.sh
s=$(dev SATADISK0001); echo "SATA disk: $s"; lsblk -o NAME,TRAN,MODEL,SERIAL $s
smartctl -a $s 2>&1 | head -30 | tee /tmp/smart-sata.out; smartctl -a $s >/dev/null 2>&1; echo "smartctl rc=$?"
grep -qiE 'SMART overall-health|SMART support is: Available|Device Model|Serial Number' /tmp/smart-sata.out && res smartctl-a-sata PASS "$(grep -E 'Serial Number|Device Model' /tmp/smart-sata.out | tr -s ' ' | tr '\n' ';')" || res smartctl-a-sata FAIL
hdparm -I $s 2>&1 | head -25 | tee /tmp/hdparm.out
grep -q 'SATADISK0001' /tmp/hdparm.out && res hdparm-I-sata PASS "serial found in identify data" || res hdparm-I-sata FAIL
n=/dev/nvme0n1; [ -b $n ] || n=$(dev NVMEDISK001)
smartctl -a ${n%n1} 2>&1 | head -25 | tee /tmp/smart-nvme.out
grep -qiE 'NVMe|Model Number' /tmp/smart-nvme.out && res smartctl-a-nvme PASS "$(grep -E 'Model Number|Serial Number' /tmp/smart-nvme.out | tr -s ' ' | tr '\n' ';')" || res smartctl-a-nvme FAIL
nvme smart-log ${n%n1} 2>&1 | head -20 | tee /tmp/nvme-smart.out
grep -q 'critical_warning' /tmp/nvme-smart.out && res nvme-smart-log PASS "$(grep -E 'critical_warning|temperature' /tmp/nvme-smart.out | tr -s ' ' | tr '\n' ';')" || res nvme-smart-log FAIL
for x in $s $n; do rm -rf /tmp/aud; diskaudit $x -o /tmp/aud > /tmp/aud.out 2>&1; echo "diskaudit $x rc=$?"; cat /tmp/aud.out | head -30; ls /tmp/aud/*/ | head -40; done
f=$(ls -d /tmp/aud/*nvme* 2>/dev/null | head -1); [ -n "$f" ] && grep -q '\[OK\]' $f/summary.txt && grep -q 'nvme-smart-log.txt' <(ls $f) && res diskaudit-nvme-summary-and-files PASS "$(grep -c '^\[' $f/summary.txt) verdict lines" || res diskaudit-nvme-summary-and-files FAIL
f=$(ls -d /tmp/aud/*-"$(basename "$s")"-* 2>/dev/null | head -1); [ -n "$f" ] && [ -s "$f/hdparm-I.txt" ] && [ -s "$f/summary.txt" ] && res diskaudit-sata-summary-and-files PASS || res diskaudit-sata-summary-and-files FAIL
grep -rEl 'refused' /tmp/aud/*/refused.txt 2>/dev/null && res diskaudit-guard-refused-nothing FAIL || res diskaudit-guard-refused-nothing PASS
# the read-only guard of diskaudit really blocks write-capable commands
bash -c 'ALLOWED=; source <(sed -n "/^nvme_ok()/,/^}/p" /usr/local/sbin/diskaudit); for c in format sanitize set-feature fw-download device-self-test telemetry-log; do nvme_ok $c && echo "ALLOWED $c"; done; echo guard-checked' | tee /tmp/guard.out
grep -q ALLOWED /tmp/guard.out && res diskaudit-nvme-allowlist-blocks-writers FAIL "$(grep ALLOWED /tmp/guard.out | tr '\n' ' ')" || res diskaudit-nvme-allowlist-blocks-writers PASS
