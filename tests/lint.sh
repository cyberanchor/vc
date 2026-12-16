#!/bin/bash
# Run shellcheck + syntax checks on every shell script of the repository (in a container; nothing installed on the host).
# usage: tests/lint.sh [podman|docker]
set -euo pipefail
cd "$(dirname "$0")/.."
ENGINE=${1:-podman}
list() {
	ls src/* build.sh scripts/*.sh tests/*.sh tests/guest/*.sh extras/arch/*.sh live-build/auto/* \
	   live-build/config/hooks/normal/*.chroot live-build/config/hooks/normal/*.binary live-build/config/includes.chroot_after_packages/etc/initramfs-tools/hooks/*
}
list > /tmp/vcnvme-lint-list.txt
"$ENGINE" run --rm -v "$PWD:/r:ro" -v /tmp/vcnvme-lint-list.txt:/list:ro -w /r docker.io/library/debian:trixie bash -c '
	set -e
	apt-get update -qq >/dev/null && apt-get install -y -qq shellcheck >/dev/null
	shellcheck --version | sed -n 2p
	while read -r f; do
		if head -n1 "$f" | grep -q bash; then bash -n "$f"; else sh -n "$f"; fi
	done < /list
	echo "syntax OK: $(wc -l < /list) files"
	xargs shellcheck -x -S warning < /list && echo "shellcheck OK"
'
