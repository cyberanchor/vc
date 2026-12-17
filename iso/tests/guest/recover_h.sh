#!/bin/bash
# shellcheck disable=SC2086,SC2015,SC2012  # test script: device paths come from lsblk and have no blanks; "A && res PASS || res FAIL" is the intended idiom (res never fails)
# 4h: nwipe --autonuke --nogui --method=zero
# shellcheck source=common.sh
. /root/t/common.sh
d=$(dev NWIPE0000001); sz=$(blockdev --getsize64 $d)
dd if=/dev/urandom of=$d bs=1M count=$((sz/1048576)) status=none; cmp -s -n $sz $d /dev/zero && echo "ALREADY ZERO (bad)" || echo "disk holds random data before nwipe"
before=$(sha256sum $d | cut -d' ' -f1)
timeout 600 nwipe --autonuke --nogui --method=zero --verify=off --nowait $d >/tmp/nwipe.out 2>&1; echo "nwipe rc=$?"; tail -15 /tmp/nwipe.out
sync; after=$(sha256sum $d | cut -d' ' -f1)
cmp -s -n $sz $d /dev/zero && res nwipe-zero-method-reads-back-all-zeros PASS "disk hash changed: $([ "$before" != "$after" ] && echo yes || echo NO)" || res nwipe-zero-method-reads-back-all-zeros FAIL "$(cmp -n $sz $d /dev/zero 2>&1 | head -1)"
