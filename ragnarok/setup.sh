#!/usr/bin/env bash
#
# Ragnarok Vahalla Notebook - integration script
# Target: CyberInfintyKernel (Exynos 990 / 4.19) -> Galaxy Note20 Ultra 4G (c2slte)
#
# What it does:
#   1. applies the SUSFS compat / GPU OC / kernel-name patches
#   2. pulls susfs4ksu and integrates the kernel-side SUSFS patch
#   3. wires SUSFS into the KernelSU-Next tree (the upstream glue patch is
#      written for the original KernelSU, so repair_susfs_ksu_next.py
#      re-applies the hunks it leaves rejected on our pinned 'throne' era
#      KernelSU-Next submodule)
#   4. links KernelSU-Next into the kernel build as drivers/kernelsu
#   5. regenerates the SUSFS fragment of arch/arm64/configs/ksu.config
#
# Usage:
#   ./ragnarok/setup.sh                 # default susfs ref: tested pin
#   SUSFS_REF=kernel-4.19 ./ragnarok/setup.sh
#   SKIP_PATCHES=1 ./ragnarok/setup.sh  # only redo the SUSFS wiring
#
set -euo pipefail

KERNEL_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUNDLE_DIR="$KERNEL_ROOT/ragnarok"
PATCH_DIR="$BUNDLE_DIR/patches"
SUSFS_REF="${SUSFS_REF:-001e69919c6271f690fd00b17e4c721c9e599152}"
SUSFS_FALLBACK_REF="kernel-4.19"
SUSFS_URLS=(
  "https://gitlab.com/simonpunk/susfs4ksu.git"
  "https://github.com/Ante0/susfs4ksu.git"
  "https://github.com/Star-Seven/susfs4ksu.git"
)

log() { printf '\n\033[1;36m[ragnarok]\033[0m %s\n' "$*"; }
die() { printf '\n\033[1;31m[ragnarok] ERROR:\033[0m %s\n' "$*" >&2; exit 1; }

show_rejects() {
  local rej
  while IFS= read -r rej; do
    log "rejected hunk: $rej"
    sed -n '1,60p' "$rej"
  done < <(find "$KERNEL_ROOT" -name '*.rej' -not -path '*/.ragnarok_susfs/*' 2>/dev/null)
  return 0
}

# git clone --branch only understands branches and tags, so fall back to an
# init+fetch to support pinning SUSFS_REF to a raw commit SHA.
clone_susfs() { # <url> <ref> <dest>
  rm -rf "$3"
  if git clone --depth=1 --branch "$2" "$1" "$3" 2>/dev/null; then
    return 0
  fi
  git init -q "$3" 2>/dev/null || return 1
  git -C "$3" remote add origin "$1" || return 1
  git -C "$3" fetch -q --depth=1 origin "$2" || return 1
  git -C "$3" checkout -q FETCH_HEAD
}

cd "$KERNEL_ROOT"

# ---------------------------------------------------------------------------
# 0. sanity
# ---------------------------------------------------------------------------
[ -f "arch/arm64/configs/exynos9830_defconfig" ] \
  || die "run this from the root of the CyberInfintyKernel tree"

if [ ! -f "KernelSU-Next/kernel/Kconfig" ]; then
  log "initialising the KernelSU-Next submodule"
  git submodule update --init --recursive KernelSU-Next \
    || die "could not init KernelSU-Next submodule"
fi

# ---------------------------------------------------------------------------
# 1. kernel patches (SUSFS compat + GPU OC + name + thermal de-throttle)
#    0000-susfs-4.19-namespace-compat.patch moves Samsung's <linux/fslog.h>
#    include out of the way of the upstream susfs 4.19 hunk #1 (it expects a
#    blank line there -- a middle-of-context mismatch that --fuzz can never
#    bridge) while keeping fslog.h available: the base kernel needs its
#    ST_LOG() macro in fs/namespace.c.
#    0003-thermal-dethrottle.patch stops the thermal framework from
#    clamping CPU frequency or hotplugging cores (thermal-guard KSU module
#    is the safety net).
#    0004-mali-bv-r38p1-pm-coarse-demand.patch re-adds the coarse-demand
#    GPU power policy object that the bv_r38p1 Kbuild trim dropped while
#    mali_kbase_pm_policy.c still references it (vmlinux link failure).
# ---------------------------------------------------------------------------
if [ "${SKIP_PATCHES:-0}" != "1" ]; then
  log "applying ragnarok patches"
  for p in "$PATCH_DIR"/*.patch; do
    [ -e "$p" ] || continue
    if git apply --check "$p" 2>/dev/null; then
      git apply "$p"
      log "  applied $(basename "$p")"
    elif patch -p1 --dry-run --fuzz=3 -N < "$p" >/dev/null 2>&1; then
      patch -p1 --fuzz=3 -N < "$p"
      log "  applied with fuzz: $(basename "$p")"
    else
      log "  SKIP $(basename "$p") (already applied or context changed)"
    fi
  done
fi

# ---------------------------------------------------------------------------
# 2. fetch susfs4ksu
# ---------------------------------------------------------------------------
SUSFS_TMP="$KERNEL_ROOT/.ragnarok_susfs"
rm -rf "$SUSFS_TMP"

log "cloning susfs4ksu (preferred ref: $SUSFS_REF, fallback: $SUSFS_FALLBACK_REF)"
cloned=0
for url in "${SUSFS_URLS[@]}"; do
  for ref in "$SUSFS_REF" "$SUSFS_FALLBACK_REF"; do
    if clone_susfs "$url" "$ref" "$SUSFS_TMP"; then
      log "  using $url @ $ref"
      cloned=1
      break 2
    fi
  done
done
[ "$cloned" = "1" ] || die "could not clone susfs4ksu from any mirror"

# ---------------------------------------------------------------------------
# 3. integrate the kernel-side SUSFS patch
# ---------------------------------------------------------------------------
log "copying fs/susfs sources and headers"
cp -v "$SUSFS_TMP/kernel_patches/fs/"* "$KERNEL_ROOT/fs/"
mkdir -p "$KERNEL_ROOT/include/linux"
cp -v "$SUSFS_TMP/kernel_patches/include/linux/"* "$KERNEL_ROOT/include/linux/"

log "applying 50_add_susfs_in_kernel-4.19.patch"
if ! patch -p1 --fuzz=3 -N < "$SUSFS_TMP/kernel_patches/50_add_susfs_in_kernel-4.19.patch"; then
  show_rejects
  die "the 4.19 SUSFS patch did not apply - resolve the rejects and re-run"
fi

# ---------------------------------------------------------------------------
# 4. wire SUSFS into KernelSU-Next
#    The upstream 10_enable_susfs_for_ksu.patch targets the original
#    KernelSU; on the KernelSU-Next commit pinned in this repo it leaves 5
#    rejected hunks (kernel/Makefile, apk_sign.c, core_hook.c, rules.c),
#    which repair_susfs_ksu_next.py re-applies with KernelSU-Next context.
# ---------------------------------------------------------------------------
log "applying 10_enable_susfs_for_ksu.patch into KernelSU-Next"
if ! ( cd "$KERNEL_ROOT/KernelSU-Next" && \
       patch -p1 --fuzz=3 -N < "$SUSFS_TMP/kernel_patches/KernelSU/10_enable_susfs_for_ksu.patch" ); then
  log "  upstream patch left rejects; repairing them for this KernelSU-Next tree"
  python3 "$BUNDLE_DIR/repair_susfs_ksu_next.py" "$KERNEL_ROOT/KernelSU-Next" \
    || { show_rejects; die "the KernelSU-Next SUSFS glue patch did not apply"; }
  find "$KERNEL_ROOT/KernelSU-Next" -name '*.rej' -delete
  find "$KERNEL_ROOT/KernelSU-Next" -name '*.orig' -delete
fi

# ---------------------------------------------------------------------------
# 4.5 unconditional post-glue fixups for the pinned KernelSU-Next tree
#     - the glue patch adds a non-static ksu_access_ok() next to the
#       'static inline' copy this pin still ships -> clang fails with
#       "static declaration of 'ksu_access_ok' follows non-static
#       declaration" (drivers/kernelsu/kernel_compat.c)
#     - this pin compiles selinux/*.o straight from kernel/Makefile, so
#       the KSU_COMPAT_HAS_CURRENT_SID auto-detection that lives in
#       kernel/selinux/Makefile never runs -> selinux.c redefines the
#       current_sid() that the kernel's own objsec.h already provides
# ---------------------------------------------------------------------------
log "applying post-glue fixups to KernelSU-Next"
python3 "$BUNDLE_DIR/dedupe_ksu_access_ok.py" \
  "$KERNEL_ROOT/KernelSU-Next/kernel/kernel_compat.c" \
  || die "could not dedupe ksu_access_ok in KernelSU-Next"
python3 "$BUNDLE_DIR/fix_selinux_compat_flags.py" "$KERNEL_ROOT/KernelSU-Next" \
  || die "could not set up the KSU_COMPAT flags in KernelSU-Next"

# ---------------------------------------------------------------------------
# 5. link KernelSU-Next into the kernel build
#    drivers/Makefile (obj-$(CONFIG_KSU) += kernelsu/) and drivers/Kconfig
#    (source "drivers/kernelsu/Kconfig") are already prepared in this tree;
#    only the kernelsu directory itself was missing.
# ---------------------------------------------------------------------------
log "linking KernelSU-Next into the build as drivers/kernelsu"
ln -sfn ../KernelSU-Next/kernel "$KERNEL_ROOT/drivers/kernelsu"
grep -q 'obj-$(CONFIG_KSU) += kernelsu/' "$KERNEL_ROOT/drivers/Makefile" \
  || die "drivers/Makefile lost its CONFIG_KSU entry"
grep -q 'drivers/kernelsu/Kconfig' "$KERNEL_ROOT/drivers/Kconfig" \
  || die "drivers/Kconfig lost its kernelsu source entry"

# ---------------------------------------------------------------------------
# 6. regenerate the SUSFS fragment of ksu.config
# ---------------------------------------------------------------------------
log "regenerating SUSFS options in arch/arm64/configs/ksu.config"
python3 "$BUNDLE_DIR/gen_susfs_config.py" \
  --kconfig "$KERNEL_ROOT/KernelSU-Next/kernel/Kconfig" \
  --fragment "$KERNEL_ROOT/arch/arm64/configs/ksu.config"

# ---------------------------------------------------------------------------
# 7. cleanup + report
# ---------------------------------------------------------------------------
rm -rf "$SUSFS_TMP"

log "done. next steps:"
printf '    %s\n' \
  "CI build    : push and run the 'Ragnarok Vahalla Notebook (c2slte)' workflow" \
  "local build : ./build.sh -m c2slte -k y" \
  "output      : build/out/c2slte/*.zip (flashable in recovery)"
