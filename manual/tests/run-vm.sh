#!/bin/bash
# MIT License, (c) 2026 cyberanchor (test helper, see README)
# usage: run.sh RUNNAME [sections]
cd /root/vcmanual
rm -f w/disk*.img w/nvme.img; truncate -s 2G w/disk1.img; truncate -s 1G w/disk2.img; truncate -s 1G w/disk3.img; truncate -s 1G w/nvme.img
podman run --rm --name vcmanual-vm --device /dev/kvm -v /root/vcmanual/w:/w -v /root/vcmanual/t:/t -v /root/vcmanual/vcnvme-live-debian13-amd64.iso:/iso.iso:ro localhost/vcmanual-qemu python3 /t/vmtests.py /t/logs/$1.log $2 > /root/vcmanual/logs/$1.stdout 2>&1
python3 - /root/vcmanual/t/logs/$1.log <<PY
import re,sys
p=sys.argv[1]; s=open(p,errors="replace").read().replace("\r\n","\n").replace("\r","\n")
s=re.sub(r"Done: [^\n]*\n?","",s)
open(p,"w").write(s)
PY
echo finished > /root/vcmanual/logs/$1.done
