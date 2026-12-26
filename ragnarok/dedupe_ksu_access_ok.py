#!/usr/bin/env python3
"""Drop the duplicate `static inline ksu_access_ok()` that KernelSU-Next ships
after susfs4ksu's 10_enable_susfs_for_ksu.patch has added the non-static
`int ksu_access_ok()` copy (which the SUSFS code in core_hook.c calls).

Both copies are version-aware (pre-5.0 kernels pass VERIFY_READ), so keeping
the non-static one is enough; clang refuses to compile two definitions with
different linkage:

  kernel_compat.c:187:19: error: static declaration of 'ksu_access_ok'
  follows non-static declaration

Usage: dedupe_ksu_access_ok.py <kernel_compat.c>
"""
import re
import sys

path = sys.argv[1]
with open(path) as f:
    src = f.read()

if "static inline int ksu_access_ok(" not in src:
    print("  no static inline ksu_access_ok present - nothing to do")
    sys.exit(0)

if not re.search(r"^int ksu_access_ok\(", src, re.M):
    print("  non-static ksu_access_ok not found - refusing to strip the only copy")
    sys.exit(1)

pattern = re.compile(
    r"static inline int ksu_access_ok\(const void \*addr, unsigned long size\)\n"
    r"\{\n"
    r"#if LINUX_VERSION_CODE >= KERNEL_VERSION\(5,0,0\)\n"
    r"\treturn access_ok\(addr, size\);\n"
    r"#else\n"
    r"\treturn access_ok\(VERIFY_READ, addr, size\);\n"
    r"#endif\n"
    r"\}\n"
    r"\n?",
    re.M,
)

src2, n = pattern.subn("", src, count=1)
if n != 1:
    print("  static inline ksu_access_ok body did not match the expected shape")
    sys.exit(1)

with open(path, "w") as f:
    f.write(src2)
print("  dropped duplicate static inline ksu_access_ok from kernel_compat.c")
