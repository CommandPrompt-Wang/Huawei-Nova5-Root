import re
p = "/home/commandprompt/k414-mod/ksu/infra/file_wrapper.c"
s = open(p).read()
orig = s

# 1) iopoll: 4.14 has no ->iopoll
s = s.replace(
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 1, 0)\nstatic int ksu_wrapper_iopoll",
    "#if LINUX_VERSION_CODE < KERNEL_VERSION(5, 1, 0)\n/* 4.14: no ->iopoll */\n"
    "#elif LINUX_VERSION_CODE >= KERNEL_VERSION(6, 1, 0)\nstatic int ksu_wrapper_iopoll",
    1)

# 2) wrap remap_file_range function body
i = s.find("static loff_t ksu_wrapper_remap_file_range")
if i >= 0:
    j = s.find("\n}\n", i)
    j += len("\n}\n")
    s = s[:i] + "#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 19, 0)\n" + s[i:j] + "#endif\n" + s[j:]

# 3) wrap fadvise function
i = s.find("static int ksu_wrapper_fadvise")
if i >= 0:
    j = s.find("\n}\n", i)
    j += len("\n}\n")
    s = s[:i] + "#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 4, 0)\n" + s[i:j] + "#endif\n" + s[j:]

# 4) assignments
s = s.replace(
    "    p->ops.iopoll = fp->f_op->iopoll ? ksu_wrapper_iopoll : NULL;\n",
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 1, 0)\n"
    "    p->ops.iopoll = fp->f_op->iopoll ? ksu_wrapper_iopoll : NULL;\n#endif\n",
    1)

s = s.replace(
    "    p->ops.remap_file_range = fp->f_op->remap_file_range ? ksu_wrapper_remap_file_range : NULL;\n"
    "    p->ops.fadvise = fp->f_op->fadvise ? ksu_wrapper_fadvise : NULL;\n",
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 19, 0)\n"
    "    p->ops.remap_file_range = fp->f_op->remap_file_range ? ksu_wrapper_remap_file_range : NULL;\n#endif\n"
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 4, 0)\n"
    "    p->ops.fadvise = fp->f_op->fadvise ? ksu_wrapper_fadvise : NULL;\n#endif\n",
    1)

# 5) mmap_supported_flags only exists >= 4.15
s = s.replace(
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 12, 0)\n"
    "    p->ops.fop_flags = fp->f_op->fop_flags;\n"
    "#else\n"
    "    p->ops.mmap_supported_flags = fp->f_op->mmap_supported_flags;\n"
    "#endif\n",
    "#if LINUX_VERSION_CODE >= KERNEL_VERSION(6, 12, 0)\n"
    "    p->ops.fop_flags = fp->f_op->fop_flags;\n"
    "#elif LINUX_VERSION_CODE >= KERNEL_VERSION(4, 15, 0)\n"
    "    p->ops.mmap_supported_flags = fp->f_op->mmap_supported_flags;\n"
    "#endif\n",
    1)

print("changed:", s != orig)
open(p, "w").write(s)
