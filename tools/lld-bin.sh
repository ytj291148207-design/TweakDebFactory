#!/bin/sh
# This script is passed as `-fuse-ld=<file>` to clang, so it must behave like a
# linker binary. Prefer the LLVM 24 ld64.lld installed by apt.
if [ -x /usr/lib/llvm-24/bin/ld64.lld ]; then
  exec /usr/lib/llvm-24/bin/ld64.lld "$@"
fi
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
if [ -x "$ROOT/tools/lldroot/usr/lib/llvm-24/bin/ld64.lld" ]; then
  export LD_LIBRARY_PATH="$ROOT/tools/lldroot/usr/lib/x86_64-linux-gnu:$ROOT/tools/lldroot/usr/lib/llvm-24/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  exec "$ROOT/tools/lldroot/usr/lib/llvm-24/bin/ld64.lld" "$@"
fi
exec "$THEOS/toolchain/linux/iphone/bin/ld64.lld" "$@"
