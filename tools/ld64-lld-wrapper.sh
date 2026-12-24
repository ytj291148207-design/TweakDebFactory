#!/bin/sh
# Link step wrapper: drive ld64.lld (LLVM 24) with the right iOS platform.
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
ARCH=arm64
for a in "$@"; do
  case "$a" in
    *arm64e*) ARCH=arm64e ;;
  esac
done
CC=/usr/lib/llvm-24/bin/clang++
[ -x "$CC" ] || CC="$THEOS/toolchain/linux/iphone/bin/clang++"
# 补上 compiler-rt 的可用性检查内建函数（clang 24 生成调用，旧 Theos 工具链没有）
RT="$ROOT/tools/rt/ovc_$ARCH.o"
if [ -f "$RT" ]; then
  set -- "$@" "$RT"
fi
exec "$CC" \
  -fuse-ld="$ROOT/tools/lld-bin.sh" \
  -Wl,-platform_version,ios,15.0,16.5 \
  -Wl,-arch,$ARCH \
  "$@"
