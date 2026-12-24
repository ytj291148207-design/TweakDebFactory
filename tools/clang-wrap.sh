#!/bin/sh
# Prefer LLVM 24: it emits authenticated ObjC isa/superclass relocations for
# arm64e (required by iOS 16 SpringBoard / Preferences on arm64e devices).
if [ -x /usr/lib/llvm-24/bin/clang ]; then
  REAL=/usr/lib/llvm-24/bin/clang
else
  REAL="$THEOS/toolchain/linux/iphone/bin/clang"
fi
"$REAL" "$@"
rc=$?
if [ "$rc" -eq 0 ]; then
  out=""; prev=""; is_obj=0; is_ae=0
  for a in "$@"; do
    [ "$a" = "-c" ] && is_obj=1
    case "$a" in *arm64e*) is_ae=1 ;; esac
    [ "$prev" = "-o" ] && out="$a"
    prev="$a"
  done
  if [ "$is_obj" = 1 ] && [ "$is_ae" = 1 ] && [ -n "$out" ] && [ -f "$out" ]; then
    python3 - "$out" <<'PY'
import struct, sys
p = sys.argv[1]
d = bytearray(open(p, 'rb').read())
if len(d) >= 12 and d[:4] == b'\xcf\xfa\xed\xfe':
    cpu, sub = struct.unpack_from('<II', d, 4)
    if cpu == 0x0100000c:
        struct.pack_into('<I', d, 8, 0x80000002)
        open(p, 'wb').write(d)
PY
  fi
fi
exit $rc
