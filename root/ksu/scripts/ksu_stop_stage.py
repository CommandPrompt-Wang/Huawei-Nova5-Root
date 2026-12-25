p = "/home/commandprompt/k414-mod/ksu/core/init.c"
s = open(p).read()

# define macro at top (after includes / near kernelsu_init)
if "KSU_MAYBE_STOP" not in s:
    anchor = "int __init kernelsu_init(void)\n"
    macro = ("#ifndef KSU_STOP_STAGE\n"
             "#define KSU_STOP_STAGE 0\n"
             "#endif\n"
             "#define KSU_MAYBE_STOP(n) do { if (KSU_STOP_STAGE == (n)) return 0; } while (0)\n\n")
    s = s.replace(anchor, macro + anchor, 1)

# after each ksu_dbg("S..") line, add KSU_MAYBE_STOP
import re
lines = s.split("\n")
out = []
count = 0
for ln in lines:
    out.append(ln)
    m = re.match(r'\s*ksu_dbg\("(S\d+[a-z]?) ', ln)
    if m:
        tag = m.group(1)
        num = "".join(ch for ch in tag if ch.isdigit())
        if num:
            out.append("        KSU_MAYBE_STOP(%s);" % num)
            count += 1
s = "\n".join(out)
open(p, "w").write(s)
print("stop markers added:", count)
