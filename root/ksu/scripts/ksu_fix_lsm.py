p = "/home/commandprompt/k414-mod/ksu/hook/lsm_hook.c"
s = open(p).read()
n = 0

def rep(a, b):
    global s, n
    if a not in s:
        print("MISS:", a[:60].replace("\n", "\\n"))
        return
    s = s.replace(a, b, 1)
    n += 1

rep("    struct hlist_head *head;\n", "    struct list_head *head;\n")
rep("    head = (struct hlist_head *)heads_addr;\n    struct hlist_head *head_end = (struct hlist_head *)(heads_addr + heads_size);\n",
    "    head = (struct list_head *)heads_addr;\n    struct list_head *head_end = (struct list_head *)(heads_addr + heads_size);\n")
rep("        hlist_for_each_entry (entry, head, list) {\n            void **slot = (void **)((char *)entry + hook->hook_offset);\n            void *current_origin = READ_ONCE(*slot);\n            int j;\n            for (j = 0; j < ksu_lsm_hook_count; j++) {\n                if (ksu_lsm_hook_entries[j].hook->replacement == current_origin) {\n                    current_origin = ksu_lsm_hook_entries[j].hook->original;\n                    break;\n                }\n            }\n            if (current_origin == hook->replacement) {\n                ret = -EALREADY;\n                goto out_unlock;\n            }\n            if (current_origin == target) {\n",
    "        list_for_each_entry(entry, head, list) {\n            void **slot = (void **)((char *)entry + hook->hook_offset);\n            void *current_origin = READ_ONCE(*slot);\n            int j;\n            for (j = 0; j < ksu_lsm_hook_count; j++) {\n                if (ksu_lsm_hook_entries[j].hook->replacement == current_origin) {\n                    current_origin = ksu_lsm_hook_entries[j].hook->original;\n                    break;\n                }\n            }\n            if (current_origin == hook->replacement) {\n                ret = -EALREADY;\n                goto out_unlock;\n            }\n            if (current_origin == target) {\n")
rep("                head += hook->offset;\n                if (head < (struct hlist_head *)heads_addr || head >= head_end) {\n",
    "                head += hook->offset;\n                if (head < (struct list_head *)heads_addr || head >= head_end) {\n")
rep("                // just check if already hooked\n                hlist_for_each_entry (entry, head, list) {\n",
    "                // just check if already hooked\n                list_for_each_entry(entry, head, list) {\n")
rep("                if (head->first) {\n                    selected_entry = hlist_entry(head->first, struct security_hook_list, list);\n                    selected_slot = (void **)((char *)selected_entry + hook->hook_offset);\n                    selected_origin = *selected_slot;\n                } else {\n                    selected_entry = &hook->list;\n                    hook->list.head = head;\n                    hook->list.list.next = NULL;\n                    hook->list.list.pprev = &head->first;\n                    hook->list.lsm = \"ksu\";\n                    *(void **)((char *)selected_entry + hook->hook_offset) = hook->replacement;\n                    selected_slot = (void **)&head->first;\n                    selected_origin = NULL;\n                }\n",
    "                if (!list_empty(head)) {\n                    selected_entry = list_first_entry(head, struct security_hook_list, list);\n                    selected_slot = (void **)((char *)selected_entry + hook->hook_offset);\n                    selected_origin = *selected_slot;\n                } else {\n                    selected_entry = &hook->list;\n                    hook->list.head = head;\n                    hook->list.list.next = head;\n                    hook->list.list.prev = head;\n                    hook->list.lsm = \"ksu\";\n                    *(void **)((char *)selected_entry + hook->hook_offset) = hook->replacement;\n                    selected_slot = (void **)&head->next;\n                    selected_origin = NULL;\n                }\n")
rep("        ret = ksu_lsm_hook_patch_slot(selected_slot, &hook->list);\n",
    "        ret = ksu_lsm_hook_patch_slot(selected_slot, &hook->list.list);\n")
rep("        slot = (void **)&hook->list.head->first;\n        pr_info(\"unhook patch head->first\\n\");\n",
    "        slot = (void **)&hook->list.head->next;\n        pr_info(\"unhook patch head->next\\n\");\n")

print("replacements:", n)
open(p, "w").write(s)
