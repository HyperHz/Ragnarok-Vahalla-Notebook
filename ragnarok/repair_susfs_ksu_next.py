#!/usr/bin/env python3
"""Repair the rejected hunks of susfs4ksu's 10_enable_susfs_for_ksu.patch
against the KernelSU-Next commit pinned by Ragnarok-Vahalla-Notebook
(0d6bdc6364cbfc73517dcfdf7ab23b0ba8045553, the 2025-09 'throne' tree).

Run this INSIDE the KernelSU-Next tree AFTER the upstream patch has been
applied with `patch -p1 --fuzz=3 -N < 10_enable_susfs_for_ksu.patch`.
14 of the 18 files patch cleanly; this script fixes the 5 rejected hunks
in kernel/Makefile, kernel/apk_sign.c, kernel/core_hook.c and
kernel/selinux/rules.c by re-implementing their intent against the
KernelSU-Next code layout (ksu_try_umount/susfs_try_umount_all already
exist, expected_manager_size/hash variables, extra sucompat externs).

Usage: python3 repair_susfs_ksu_next.py /path/to/KernelSU-Next
"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()


def edit(rel, old, new, expect=1):
    p = ROOT / rel
    text = p.read_text()
    n = text.count(old)
    assert n == expect, (
        f"{rel}: expected {expect} occurrence(s) of anchor, found {n}:\n{old[:100]!r}"
    )
    p.write_text(text.replace(old, new))
    print(f"  fixed {rel}")


# ---------------------------------------------------------------------------
# 1. kernel/core_hook.c - rejected hunk #2 (susfs declarations + renames)
# ---------------------------------------------------------------------------
SUSFS_BLOCK = (
    "#ifdef CONFIG_KSU_SUSFS\n"
    "bool susfs_is_allow_su(void)\n"
    "{\n"
    "\tif (ksu_is_manager()) {\n"
    "\t\t// we are manager, allow!\n"
    "\t\treturn true;\n"
    "\t}\n"
    "\treturn ksu_is_allow_uid(current_uid().val);\n"
    "}\n"
    "\n"
    "extern u32 susfs_zygote_sid;\n"
    "extern bool susfs_is_mnt_devname_ksu(struct path *path);\n"
    "#ifdef CONFIG_KSU_SUSFS_ENABLE_LOG\n"
    "extern bool susfs_is_log_enabled __read_mostly;\n"
    "#endif\n"
    "#ifdef CONFIG_KSU_SUSFS_TRY_UMOUNT\n"
    "extern void susfs_run_try_umount_for_current_mnt_ns(void);\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_TRY_UMOUNT\n"
    "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
    "static bool susfs_is_umount_for_zygote_system_process_enabled = false;\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
    "#ifdef CONFIG_KSU_SUSFS_AUTO_ADD_SUS_BIND_MOUNT\n"
    "extern bool susfs_is_auto_add_sus_bind_mount_enabled;\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_AUTO_ADD_SUS_BIND_MOUNT\n"
    "#ifdef CONFIG_KSU_SUSFS_AUTO_ADD_SUS_KSU_DEFAULT_MOUNT\n"
    "extern bool susfs_is_auto_add_sus_ksu_default_mount_enabled;\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_AUTO_ADD_SUS_KSU_DEFAULT_MOUNT\n"
    "#ifdef CONFIG_KSU_SUSFS_AUTO_ADD_TRY_UMOUNT_FOR_BIND_MOUNT\n"
    "extern bool susfs_is_auto_add_try_umount_for_bind_mount_enabled;\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_AUTO_ADD_TRY_UMOUNT_FOR_BIND_MOUNT\n"
    "\n"
    "static inline void susfs_on_post_fs_data(void) {\n"
    "\tstruct path path;\n"
    "#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
    "\tif (!kern_path(DATA_ADB_UMOUNT_FOR_ZYGOTE_SYSTEM_PROCESS, 0, &path)) {\n"
    "\t\tsusfs_is_umount_for_zygote_system_process_enabled = true;\n"
    "\t\tpath_put(&path);\n"
    "\t}\n"
    "\tpr_info(\"susfs_is_umount_for_zygote_system_process_enabled: %d\\n\", susfs_is_umount_for_zygote_system_process_enabled);\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
    "#ifdef CONFIG_KSU_SUSFS_AUTO_ADD_SUS_BIND_MOUNT\n"
    "\tif (!kern_path(DATA_ADB_NO_AUTO_ADD_SUS_BIND_MOUNT, 0, &path)) {\n"
    "\t\tsusfs_is_auto_add_sus_bind_mount_enabled = false;\n"
    "\t\tpath_put(&path);\n"
    "\t}\n"
    "\tpr_info(\"susfs_is_auto_add_sus_bind_mount_enabled: %d\\n\", susfs_is_auto_add_sus_bind_mount_enabled);\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_AUTO_ADD_SUS_BIND_MOUNT\n"
    "#ifdef CONFIG_KSU_SUSFS_AUTO_ADD_SUS_KSU_DEFAULT_MOUNT\n"
    "\tif (!kern_path(DATA_ADB_NO_AUTO_ADD_SUS_KSU_DEFAULT_MOUNT, 0, &path)) {\n"
    "\t\tsusfs_is_auto_add_sus_ksu_default_mount_enabled = false;\n"
    "\t\tpath_put(&path);\n"
    "\t}\n"
    "\tpr_info(\"susfs_is_auto_add_sus_ksu_default_mount_enabled: %d\\n\", susfs_is_auto_add_sus_ksu_default_mount_enabled);\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_AUTO_ADD_SUS_KSU_DEFAULT_MOUNT\n"
    "#ifdef CONFIG_KSU_SUSFS_AUTO_ADD_TRY_UMOUNT_FOR_BIND_MOUNT\n"
    "\tif (!kern_path(DATA_ADB_NO_AUTO_ADD_TRY_UMOUNT_FOR_BIND_MOUNT, 0, &path)) {\n"
    "\t\tsusfs_is_auto_add_try_umount_for_bind_mount_enabled = false;\n"
    "\t\tpath_put(&path);\n"
    "\t}\n"
    "\tpr_info(\"susfs_is_auto_add_try_umount_for_bind_mount_enabled: %d\\n\", susfs_is_auto_add_try_umount_for_bind_mount_enabled);\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS_AUTO_ADD_TRY_UMOUNT_FOR_BIND_MOUNT\n"
    "}\n"
    "#endif // #ifdef CONFIG_KSU_SUSFS\n"
    "\n"
)

edit(
    "kernel/core_hook.c",
    '#include "kernel_compat.h"\n\nstatic bool ksu_module_mounted = false;',
    '#include "kernel_compat.h"\n\n' + SUSFS_BLOCK + 'static bool ksu_module_mounted = false;',
)

edit(
    "kernel/core_hook.c",
    "extern int handle_sepolicy(",
    "extern int ksu_handle_sepolicy(",
)

edit(
    "kernel/core_hook.c",
    "static inline bool is_allow_su()\n{\n\tif (is_manager()) {",
    "static inline bool is_allow_su()\n{\n\tif (ksu_is_manager()) {",
)

# ---------------------------------------------------------------------------
# 2. kernel/core_hook.c - rejected hunk #16 (setuid umount tail)
#    KernelSU-Next already ships ksu_try_umount() and the applied hunks add
#    susfs_try_umount_all(); rewire the old manual try_umount list.
# ---------------------------------------------------------------------------
ZYG_OLD = (
    "\t// check old process's selinux context, if it is not zygote, ignore it!\n"
    "\t// because some su apps may setuid to untrusted_app but they are in global mount namespace\n"
    "\t// when we umount for such process, that is a disaster!\n"
    "\tif (!is_zygote(old->security)) {\n"
    "\t\tpr_info(\"handle umount ignore non zygote child: %d\\n\",\n"
    "\t\t\tcurrent->pid);\n"
    "\t\treturn 0;\n"
    "\t}\n"
)
ZYG_NEW = (
    "#ifndef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
    + ZYG_OLD
    + "#endif\n"
)
# ksu_ prefix only exists in KernelSU-Next's selinux.h
ZYG_NEW = ZYG_NEW.replace(
    "\tif (!is_zygote(old->security)) {",
    "\tif (!ksu_is_zygote(old->security)) {",
)
edit("kernel/core_hook.c", ZYG_OLD, ZYG_NEW)

UMOUNT_OLD = (
    "\t// fixme: use `collect_mounts` and `iterate_mount` to iterate all mountpoint and\n"
    "\t// filter the mountpoint whose target is `/data/adb`\n"
    "\ttry_umount(\"/odm\", true, 0);\n"
    "\ttry_umount(\"/system\", true, 0);\n"
    "\ttry_umount(\"/system_ext\", true, 0);\n"
    "\ttry_umount(\"/vendor\", true, 0);\n"
    "\ttry_umount(\"/product\", true, 0);\n"
    "\ttry_umount(\"/data/adb/modules\", false, MNT_DETACH);\n"
    "\n"
    "\t// try umount ksu temp path\n"
    "\ttry_umount(\"/debug_ramdisk\", false, MNT_DETACH);\n"
    "\ttry_umount(\"/sbin\", false, MNT_DETACH);\n"
    "\n"
    "\t// try umount hosts file\n"
    "\ttry_umount(\"/system/etc/hosts\", false, MNT_DETACH);\n"
    "\n"
    "\t// try umount lsposed dex2oat bins\n"
    "\ttry_umount(\"/apex/com.android.art/bin/dex2oat64\", false, MNT_DETACH);\n"
    "\ttry_umount(\"/apex/com.android.art/bin/dex2oat32\", false, MNT_DETACH);\n"
)
UMOUNT_NEW = (
    "#ifdef CONFIG_KSU_SUSFS_TRY_UMOUNT\n"
    "\t// susfs come first, and lastly umount by ksu, make sure umount in reversed order\n"
    "\tsusfs_try_umount_all(new_uid.val);\n"
    "#else\n"
    + UMOUNT_OLD.replace("\ttry_umount(", "\tksu_try_umount(")
    + "#endif\n"
)
edit("kernel/core_hook.c", UMOUNT_OLD, UMOUNT_NEW)

# ---------------------------------------------------------------------------
# 3. kernel/apk_sign.c - rejected hunk #1 (manager apk check)
#    KernelSU-Next uses expected_manager_size / expected_manager_hash.
# ---------------------------------------------------------------------------
edit(
    "kernel/apk_sign.c",
    "bool is_manager_apk(char *path)\n{",
    "bool ksu_is_manager_apk(char *path)\n{",
)
edit(
    "kernel/apk_sign.c",
    "\treturn check_v2_signature(path, expected_manager_size, expected_manager_hash);\n}",
    "#ifdef CONFIG_KSU_SUSFS\n"
    "\treturn (check_v2_signature(path, expected_manager_size, expected_manager_hash) ||\n"
    "\t\t\tcheck_v2_signature(path, 384, \"7e0c6d7278a3bb8e364e0fcba95afaf3666cf5ff3c245a3b63c8833bd0445cc4\")); // 5ec1cff\n"
    "#else\n"
    "\treturn check_v2_signature(path, expected_manager_size, expected_manager_hash);\n"
    "#endif\n"
    "}",
)

# ---------------------------------------------------------------------------
# 4. kernel/selinux/rules.c - rejected hunks #1 and #3 (symbol renames)
# ---------------------------------------------------------------------------
edit(
    "kernel/selinux/rules.c",
    "void apply_kernelsu_rules()",
    "void ksu_apply_kernelsu_rules()",
)
edit(
    "kernel/selinux/rules.c",
    "int handle_sepolicy(unsigned long arg3, void __user *arg4)",
    "int ksu_handle_sepolicy(unsigned long arg3, void __user *arg4)",
)
edit(
    "kernel/selinux/rules.c",
    "if (!getenforce()) {",
    "if (!ksu_getenforce()) {",
    expect=2,
)

# ---------------------------------------------------------------------------
# 5. kernel/Makefile - rejected hunk #2 (SUSFS_VERSION banner).
#    KernelSU-Next already auto-injects can_umount/path_umount, and nothing
#    in the patched tree needs KSU_COMPAT_HAS_* or get_cred_rcu, so only the
#    susfs version detection block is required.
# ---------------------------------------------------------------------------
edit(
    "kernel/Makefile",
    "ccflags-y += -Wno-implicit-function-declaration -Wno-strict-prototypes"
    " -Wno-int-conversion -Wno-gcc-compat\n"
    "ccflags-y += -Wno-declaration-after-statement -Wno-unused-function\n",
    "ccflags-y += -Wno-implicit-function-declaration -Wno-strict-prototypes"
    " -Wno-int-conversion -Wno-gcc-compat\n"
    "ccflags-y += -Wno-declaration-after-statement -Wno-unused-function\n"
    "\n"
    "## For susfs stuff ##\n"
    "ifeq ($(shell test -e $(srctree)/fs/susfs.c; echo $$?),0)\n"
    "$(eval SUSFS_VERSION=$(shell cat $(srctree)/include/linux/susfs.h |"
    " grep -E '^#define SUSFS_VERSION' | cut -d' ' -f3 | sed 's/\"//g'))\n"
    "$(info )\n"
    "$(info -- SUSFS_VERSION: $(SUSFS_VERSION))\n"
    "else\n"
    "$(info -- You have not integrate susfs in your kernel.)\n"
    "$(info -- Read: https://gitlab.com/simonpunk/susfs4ksu)\n"
    "endif\n",
)

print("repair complete")
