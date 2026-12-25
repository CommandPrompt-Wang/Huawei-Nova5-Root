p = "/home/commandprompt/k414-mod/ksu/core/init.c"
s = open(p).read()
if "KSU-INIT-ENTER" not in s:
    s = s.replace('    ksu_dbg("init start\\n");\n',
                  '    pr_emerg("KSU-INIT-ENTER\\n");\n    ksu_dbg("init start\\n");\n', 1)
    open(p, "w").write(s)
    print("emerg added:", "KSU-INIT-ENTER" in s)
else:
    print("already")

p2 = "/home/commandprompt/k414-mod/ksu/shims414.c"
s2 = open(p2).read()
old = '    f = filp_open("/data/local/tmp/ksu_dbg.txt", O_WRONLY | O_CREAT | O_APPEND, 0666);\n'
new = ('    f = filp_open("/data/local/tmp/ksu_dbg.txt", O_WRONLY | O_CREAT | O_APPEND, 0666);\n'
       '    if (IS_ERR(f)) { pr_emerg("ksu_dbg open fail %ld\\n", PTR_ERR(f)); return; }\n')
if old in s2 and "ksu_dbg open fail" not in s2:
    s2 = s2.replace(old, new, 1)
    open(p2, "w").write(s2)
    print("dbg error log added")
else:
    print("dbg patch:", "ksu_dbg open fail" in s2)
