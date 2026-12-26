#!/usr/bin/env python3
"""Make sure the KernelSU-Next parent kernel/Makefile sets
-DKSU_COMPAT_HAS_CURRENT_SID / -DKSU_COMPAT_HAS_SELINUX_STATE.

The pinned 'throne' KernelSU-Next tree compiles the selinux/*.o objects
directly from kernel/Makefile:

    kernelsu-objs += selinux/selinux.o
    kernelsu-objs += selinux/sepolicy.o
    kernelsu-objs += selinux/rules.o

so kernel/selinux/Makefile - which contains the auto-detection of the
kernel's own current_sid()/selinux_state - is never parsed. On kernels
whose security/selinux/include/objsec.h already provides current_sid()
(Samsung 4.19 does, at objsec.h:44), selinux.c then redefines it and the
build dies with:

    drivers/kernelsu/selinux/selinux.c:102:19: error:
    redefinition of 'current_sid'
    ../security/selinux/include/objsec.h:44:19: note: previous
    definition is here

This script appends the same two detections to kernel/Makefile so the
flags are set in the context that actually builds those objects.
Idempotent: it does nothing when the parent Makefile already defines
them or no longer builds selinux/*.o itself.

Usage: fix_selinux_compat_flags.py /path/to/KernelSU-Next
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
MK = ROOT / "kernel" / "Makefile"

DETECTION_BLOCK = """
# Ragnarok Vahalla Notebook: the selinux/*.o objects are built directly
# by THIS Makefile (kernelsu-objs += selinux/...), so the auto-detection
# in kernel/selinux/Makefile never runs. Replicate it here, otherwise
# selinux.c redefines the current_sid() that this kernel's objsec.h
# already provides.
ifeq ($(shell grep -q " current_sid(void)" $(srctree)/security/selinux/include/objsec.h; echo $$?),0)
ccflags-y += -DKSU_COMPAT_HAS_CURRENT_SID
endif

ifeq ($(shell grep -q "struct selinux_state " $(srctree)/security/selinux/include/security.h; echo $$?),0)
ccflags-y += -DKSU_COMPAT_HAS_SELINUX_STATE
endif
"""

mk = MK.read_text()

if "-DKSU_COMPAT_HAS_CURRENT_SID" in mk:
    print("  kernel/Makefile already sets KSU_COMPAT_HAS_CURRENT_SID")
    sys.exit(0)

if "kernelsu-objs += selinux/selinux.o" not in mk:
    print("  kernel/Makefile does not build selinux/*.o itself - nothing to do")
    sys.exit(0)

if not mk.endswith("\n"):
    mk += "\n"
MK.write_text(mk + DETECTION_BLOCK)
print("  added KSU_COMPAT detection to kernel/Makefile")
