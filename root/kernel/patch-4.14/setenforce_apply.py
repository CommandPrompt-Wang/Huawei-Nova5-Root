#!/usr/bin/env python3
"""Apply the setenforce interface seizure to a 4.14 SukiSU module tree.

Usage: setenforce_apply.py <module_tree>

Copies enforce_hijack.c/h into feature/ and wires them into Kbuild and
core/init.c.  The SELinux policy editing files (sepolicy_cow414.c ->
selinux/sepolicy.c, rules414.c -> selinux/rules.c) must already be in
place; the setenforce control calls ksu_control_permissive() from
rules414.c.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def patch_file(path, old, new, anchor_name):
    with open(path) as f:
        s = f.read()
    if new.strip() in s:
        print(f"{anchor_name}: already applied, skip")
        return
    if old not in s:
        raise SystemExit(f"{anchor_name}: anchor not found in {path}")
    with open(path, "w") as f:
        f.write(s.replace(old, new, 1))
    print(f"{anchor_name}: patched")


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    root = sys.argv[1]
    feature = os.path.join(root, "feature")
    os.makedirs(feature, exist_ok=True)
    for name in ("enforce_hijack.c", "enforce_hijack.h"):
        shutil.copyfile(os.path.join(HERE, name), os.path.join(feature, name))
        print(f"copied {name}")

    patch_file(
        os.path.join(root, "Kbuild"),
        "kernelsu-objs += feature/selinux_hide.o\n",
        "kernelsu-objs += feature/selinux_hide.o\n"
        "kernelsu-objs += feature/enforce_hijack.o\n",
        "Kbuild",
    )
    init_c = os.path.join(root, "core", "init.c")
    patch_file(
        init_c,
        '#include "feature/selinux_hide.h"\n',
        '#include "feature/selinux_hide.h"\n'
        '#include "feature/enforce_hijack.h"\n',
        "init.c include",
    )
    patch_file(
        init_c,
        "    ksu_selinux_hide_init();\n",
        "    ksu_selinux_hide_init();\n"
        "    ksu_enforce_hijack_init();\n",
        "init.c init call",
    )
    patch_file(
        init_c,
        "    ksu_selinux_hide_exit();\n",
        "    ksu_selinux_hide_exit();\n"
        "    ksu_enforce_hijack_exit();\n",
        "init.c exit call",
    )


if __name__ == "__main__":
    main()
