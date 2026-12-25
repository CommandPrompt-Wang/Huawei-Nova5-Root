import os

ROOT = "/home/commandprompt/k414-mod/ksu"

def patch(rel, fn):
    p = os.path.join(ROOT, rel)
    s = open(p).read()
    ns = fn(s)
    if ns != s:
        open(p, "w").write(ns)
        print("patched", rel)
    else:
        print("NO CHANGE", rel)

def shims(s):
    old = '''        if (nr == __NR_execve || nr == __NR_execveat || nr == __NR_reboot ||
            nr == __NR_setresuid || nr == __NR_newfstatat || nr == __NR_faccessat)
            ksu_log("SC nr=%d fn=%px ret=%ld\\n", nr, (void *)fn, ret);
'''
    new = '''        if (nr == __NR_execve || nr == __NR_execveat || nr == __NR_reboot ||
            nr == __NR_setresuid)
            ksu_log("SC nr=%d fn=%px ret=%ld\\n", nr, (void *)fn, ret);
'''
    if old in s:
        s = s.replace(old, new, 1)
    return s

def sucompat(s):
    # log the path right after the copy, only for the main thread
    anchor = '''    if (ret < 0) {
        pr_warn("Access filename when execve failed: %ld", ret);
        goto do_orig_execve;
    }
'''
    add = '''    if (current->pid == current->tgid)
        ksu_log("SUCOM path=%s pid=%d\\n", path, current->pid);
'''
    if "SUCOM path=" not in s and anchor in s:
        s = s.replace(anchor, anchor + add, 1)
    return s

patch("shims414.c", shims)
patch("feature/sucompat.c", sucompat)
print("done")
