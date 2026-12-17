# MIT License, (c) 2026 cyberanchor (test helper, see README)
set -x
apt-get update -qq && apt-get install -y -qq --no-install-recommends build-essential yasm pkg-config libfuse-dev libpcsclite-dev curl bzip2 xz-utils ca-certificates >/dev/null 2>&1
which wx-config || echo "wx-config: not installed"
cd /s/src/src
echo "=== (a) make NOGUI=1 without wxWidgets (manual 1.4 as written)"
make NOGUI=1 2>&1 | tail -15; echo "exit: ${PIPESTATUS[0]}"
ls -l Main/veracrypt 2>&1
make clean >/dev/null 2>&1
echo "=== (b) official console build: wxWidgets source + wxbuild"
mkdir -p /s/wx && cd /s/wx && curl -sSL -m 300 -o wx.tar.bz2 https://github.com/wxWidgets/wxWidgets/releases/download/v3.2.6/wxWidgets-3.2.6.tar.bz2 && tar xjf wx.tar.bz2 && ls
cd /s/src/src
make NOGUI=1 WXSTATIC=1 WX_ROOT=/s/wx/wxWidgets-3.2.6 wxbuild > /s/wxbuild.log 2>&1; echo "wxbuild exit: $?"; tail -3 /s/wxbuild.log
make NOGUI=1 WXSTATIC=1 -j8 > /s/make.log 2>&1; echo "make exit: $?"; tail -5 /s/make.log
ls -l Main/veracrypt; ldd Main/veracrypt; ./Main/veracrypt --version; ./Main/veracrypt -t --version
