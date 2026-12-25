import os
# 1) shim uapi/linux/mount.h for 4.14 (MS_* live in uapi/linux/fs.h)
d = "/home/commandprompt/k414-mod/ksu/compat/include/uapi/linux"
os.makedirs(d, exist_ok=True)
open(d + "/mount.h", "w").write(
    "#ifndef _KSU_COMPAT_UAPI_LINUX_MOUNT_H\n"
    "#define _KSU_COMPAT_UAPI_LINUX_MOUNT_H\n"
    "#include <linux/fs.h>\n"
    "#endif\n")

# 2) guard security_inode_init_security_anon (no such hook in 4.14)
p = "/home/commandprompt/k414-mod/ksu/infra/file_wrapper.c"
s = open(p).read()
old = ("    error = security_inode_init_security_anon(inode, &qname, context_inode);\n"
       "    if (error) {\n"
       "        iput(inode);\n"
       "        return ERR_PTR(error);\n"
       "    }\n")
new = ("#if LINUX_VERSION_CODE >= KERNEL_VERSION(4, 19, 0)\n" + old + "#endif\n")
if old in s:
    s = s.replace(old, new, 1)
    open(p, "w").write(s)
    print("file_wrapper guarded")
else:
    print("file_wrapper snippet not found")
