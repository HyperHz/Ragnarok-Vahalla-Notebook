#!/usr/bin/env python3
"""Regenerate the SUSFS block of a kernel defconfig fragment.

Reads the KernelSU-Next Kconfig, finds every `config KSU_SUSFS*` symbol and
writes `CONFIG_<SYM>=y` for the boolean ones into the fragment, between
begin/end markers, so re-running the script never duplicates lines.

Unknown option names are never hard-coded here, so a susfs version bump will
not silently drop features.
"""
import argparse
import pathlib
import re
import sys

BEGIN = "# --- Ragnarok Vahalla Notebook: SUSFS (generated) ---"
END = "# --- end Ragnarok SUSFS ---"


def bool_symbols(kconfig: str):
    """Yield (symbol, is_bool) for every KSU_SUSFS entry."""
    lines = kconfig.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^config\s+([A-Za-z0-9_]+)\s*$", lines[i])
        if m and m.group(1).startswith("KSU_SUSFS"):
            sym = m.group(1)
            kind = ""
            for j in range(i + 1, min(i + 12, len(lines))):
                t = lines[j].strip()
                if t.startswith(("bool", "tristate")):
                    kind = "bool"
                    break
                if t.startswith(("string", "int", "hex")):
                    kind = "other"
                    break
                if re.match(r"^config\s+", lines[j]):
                    break
            yield sym, kind == "bool"
        i += 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kconfig", required=True)
    ap.add_argument("--fragment", required=True)
    args = ap.parse_args()

    kcfg = pathlib.Path(args.kconfig).read_text(encoding="utf-8", errors="replace")
    frag = pathlib.Path(args.fragment)

    syms = list(bool_symbols(kcfg))
    if not syms:
        print("gen_susfs_config: no KSU_SUSFS symbols found - is the SUSFS "
              "Kconfig patch applied?", file=sys.stderr)
        return 1

    block = [BEGIN]
    for sym, is_bool in syms:
        if is_bool:
            block.append(f"CONFIG_{sym}=y")
        else:
            block.append(f"# CONFIG_{sym} is a non-boolean option, set it in menuconfig")
    block.append(END)

    text = frag.read_text(encoding="utf-8") if frag.exists() else ""
    if BEGIN in text and END in text:
        head = text.split(BEGIN)[0].rstrip("\n")
        tail = text.split(END, 1)[1].lstrip("\n")
        new = "\n".join([head, *block])
        if tail:
            new += "\n\n" + tail
        new += "\n"
    else:
        new = text.rstrip("\n") + "\n\n" + "\n".join(block) + "\n"

    frag.write_text(new, encoding="utf-8")
    enabled = sum(1 for _, b in syms if b)
    print(f"gen_susfs_config: enabled {enabled}/{len(syms)} SUSFS options in {frag}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
