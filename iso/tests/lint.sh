#!/bin/bash
# lint.sh - syntax check (bash -n / sh -n) and shellcheck of every shell script of the repository.
#
# Usage: tests/lint.sh [--local | podman | docker]
#   (default)  podman: run in a Debian trixie container (shellcheck 0.10.x); nothing is installed on the host
#   docker     the same with docker
#   --local    use the bash and shellcheck of this host (what the GitHub workflow does)
# Environment:
#   LINT_IMAGE      container image (default docker.io/library/debian:trixie; docker.io/library/ubuntu:24.04 gives shellcheck 0.9.x)
#   LINT_OPTS options for shellcheck (default: -x -S style --source-path=SCRIPTDIR)
# Run it from any directory.
#
# Exit codes: 0 all scripts pass; 1 a check failed or usage error.
set -euo pipefail

readonly PROG=lint.sh
SELF=$(readlink -f "${BASH_SOURCE[0]}")
readonly SELF
REPO_DIR=$(cd "$(dirname "$SELF")/../.." && pwd)
readonly REPO_DIR
LIST_FILE=''

die() { printf '%s: %s\n' "$PROG" "$*" >&2; exit 1; }

usage() {
	cat <<'EOT'
Usage: tests/lint.sh [--local | podman | docker]
  (default) podman   run in a Debian trixie container (shellcheck 0.10.x)
  docker             the same with docker
  --local            use the bash and shellcheck of this host
Environment: LINT_IMAGE (container image), LINT_OPTS (default: -x -S style --source-path=SCRIPTDIR).
EOT
}

# script_list: every shell script of the repository, one path per line, relative to the repository root
script_list() {
	(
		cd "$REPO_DIR"
		ls tools/* iso/build.sh iso/scripts/*.sh iso/tests/*.sh iso/tests/guest/*.sh iso/live-build/auto/*
		ls iso/live-build/config/hooks/normal/*.chroot iso/live-build/config/hooks/normal/*.binary
		ls iso/live-build/config/includes.chroot_after_packages/etc/initramfs-tools/hooks/*
	)
}

# check_scripts LIST: bash -n / sh -n, then shellcheck (run in the repository root)
check_scripts() {
	local list=$1 f
	shellcheck --version | sed -n 2p
	while read -r f; do
		if head -n1 "$f" | grep -q bash; then bash -n "$f"; else sh -n "$f"; fi
	done < "$list"
	echo "syntax OK: $(wc -l < "$list") files"
	# shellcheck disable=SC2086  # LINT_OPTS is a list of options
	xargs shellcheck ${LINT_OPTS:--x -S style --source-path=SCRIPTDIR} < "$list" && echo "shellcheck OK"
}

main() {
	local mode=${1:-podman}
	case $mode in
		-h|--help) usage; exit 0 ;;
		--check-inside) check_scripts "$2"; return ;;
		--local|podman|docker) ;;
		*) usage >&2; die "unknown argument: $mode" ;;
	esac
	LIST_FILE=$(mktemp)
	trap 'rm -f "$LIST_FILE"' EXIT
	script_list > "$LIST_FILE"
	if [ "$mode" = --local ]; then
		cd "$REPO_DIR"
		check_scripts "$LIST_FILE"
		return
	fi
	"$mode" run --rm -v "$REPO_DIR:/r:ro,Z" -v "$LIST_FILE:/list:ro,Z" -v "$SELF:/lint.sh:ro,Z" -w /r \
		-e LINT_OPTS="${LINT_OPTS:--x -S style --source-path=SCRIPTDIR}" "${LINT_IMAGE:-docker.io/library/debian:trixie}" \
		bash -c 'apt-get update -qq >/dev/null && apt-get install -y -qq shellcheck >/dev/null && bash /lint.sh --check-inside /list'
}

main "$@"
