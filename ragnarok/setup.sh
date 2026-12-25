#!/usr/bin/env bash
#
# Ragnarok Vahalla Notebook - integration script
# Target: CyberInfintyKernel (Exynos 990 / 4.19) -> Galaxy Note20 Ultra 4G (c2slte)
#
# What it does:
#   1. applies the GPU OC / kernel-name patches
#   2. pulls susfs4ksu and integrates the kernel-side SUSFS patch
#   3. wires SUSFS into the KernelSU-Next tree
#   4. regenerates the SUSFS fragment of arch/arm64/configs/ksu.config
#
# Usage:
#   ./ragnarok/setup.sh                 # default susfs ref: v1.5.12
#   SUSFS_REF=kernel-4.19 ./ragnarok/setup.sh
#   SKIP_PATCHES=1 ./ragnarok/setup.sh  # only redo the SUSFS wiring
#
set -euo pipefail

KERNEL_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUNDLE_DIR="$KERNEL_ROOT/ragnarok"
PATCH_DIR="$BUNDLE_DIR/patches"
SUSFS_REF="${SUSFS_REF:-v1.5.12}"
SUSFS_FALLBACK_REF="kernel-4.19"
SUSFS_URLS=(
  "https://gitlab.com/simonpunk/susfs4ksu.git"
  "https://github.com/Ante0/susfs4ksu.git"
  "https://github.com/Star-Seven/susfs4ksu.git"
)

log() { printf '\n\033[1;36m[ragnarok]\033[0m %s\n' "$*"; }
die() { printf '\n\033[1;31m[ragnarok] ERROR:\033[0m %s\n' "$*" >&2; exit 1; }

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
# 1. kernel patches (GPU OC + name)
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
    if git clone --depth=1 --branch "$ref" "$url" "$SUSFS_TMP" 2>/dev/null; then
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
patch -p1 --fuzz=3 -N < "$SUSFS_TMP/kernel_patches/50_add_susfs_in_kernel-4.19.patch" \
  || die "the 4.19 SUSFS patch did not apply - resolve the rejects and re-run"

log "applying 10_enable_susfs_for_ksu.patch into KernelSU-Next"
( cd "$KERNEL_ROOT/KernelSU-Next" && \
  patch -p1 --fuzz=3 -N < "$SUSFS_TMP/kernel_patches/KernelSU/10_enable_susfs_for_ksu.patch" ) \
  || die "the KernelSU-Next SUSFS glue patch did not apply"

# ---------------------------------------------------------------------------
# 4. regenerate the SUSFS fragment of ksu.config
# ---------------------------------------------------------------------------
log "regenerating SUSFS options in arch/arm64/configs/ksu.config"
python3 "$BUNDLE_DIR/gen_susfs_config.py" \
  --kconfig "$KERNEL_ROOT/KernelSU-Next/kernel/Kconfig" \
  --fragment "$KERNEL_ROOT/arch/arm64/configs/ksu.config"

# ---------------------------------------------------------------------------
# 5. cleanup + report
# ---------------------------------------------------------------------------
rm -rf "$SUSFS_TMP"

log "done. next steps:"
printf '    %s\n' \
  "CI build    : push and run the 'Ragnarok Vahalla Notebook (c2slte)' workflow" \
  "local build : ./build.sh -m c2slte -k y" \
  "output      : build/out/c2slte/*.zip (flashable in recovery)"
