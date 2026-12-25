p = "/home/commandprompt/k414-mod/ksu/manager/pkg_observer.c"
s = open(p).read()
n = 0

old_fn = ("static int ksu_handle_inode_event(struct fsnotify_mark *mark, u32 mask, struct inode *inode, struct inode *dir,\n"
          "                                  const struct qstr *file_name, u32 cookie)\n"
          "{\n"
          "    if (!file_name)\n"
          "        return 0;\n"
          "    if (mask & FS_ISDIR)\n"
          "        return 0;\n"
          "    if (file_name->len == 13 && !memcmp(file_name->name, \"packages.list\", 13)) {\n"
          "        pr_info(\"packages.list detected: %d\\n\", mask);\n"
          "        ksu_defer_track_throne();\n"
          "    }\n"
          "    return 0;\n"
          "}\n")
new_fn = ("#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 9, 0)\n" + old_fn +
          "#else\n"
          "static int ksu_handle_event(struct fsnotify_group *group, struct inode *inode,\n"
          "                            struct fsnotify_mark *mark, struct fsnotify_mark *inode_mark,\n"
          "                            u32 mask, const void *data, int data_type,\n"
          "                            const unsigned char *file_name, u32 cookie,\n"
          "                            struct fsnotify_iter_info *iter_info)\n"
          "{\n"
          "    (void)group; (void)inode; (void)mark; (void)inode_mark;\n"
          "    (void)data; (void)data_type; (void)cookie; (void)iter_info;\n"
          "    if (!file_name)\n"
          "        return 0;\n"
          "    if (mask & FS_ISDIR)\n"
          "        return 0;\n"
          "    if (strncmp((const char *)file_name, \"packages.list\", 13) == 0) {\n"
          "        pr_info(\"packages.list detected: %d\\n\", mask);\n"
          "        ksu_defer_track_throne();\n"
          "    }\n"
          "    return 0;\n"
          "}\n"
          "#endif\n")
if old_fn in s:
    s = s.replace(old_fn, new_fn, 1); n += 1

old_ops = ("static const struct fsnotify_ops ksu_ops = {\n"
           "    .handle_inode_event = ksu_handle_inode_event,\n"
           "    .free_mark = ksu_free_mark,\n"
           "};\n")
new_ops = ("static const struct fsnotify_ops ksu_ops = {\n"
           "#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 9, 0)\n"
           "    .handle_inode_event = ksu_handle_inode_event,\n"
           "#else\n"
           "    .handle_event = ksu_handle_event,\n"
           "#endif\n"
           "    .free_mark = ksu_free_mark,\n"
           "};\n")
if old_ops in s:
    s = s.replace(old_ops, new_ops, 1); n += 1

old_add = "    if (fsnotify_add_inode_mark(m, inode, 0)) {\n"
new_add = ("#if LINUX_VERSION_CODE >= KERNEL_VERSION(5, 9, 0)\n"
           "    if (fsnotify_add_inode_mark(m, inode, 0)) {\n"
           "#else\n"
           "    if (fsnotify_add_mark(m, inode, NULL, 0)) {\n"
           "#endif\n")
if old_add in s:
    s = s.replace(old_add, new_add, 1); n += 1

print("replacements:", n)
open(p, "w").write(s)
