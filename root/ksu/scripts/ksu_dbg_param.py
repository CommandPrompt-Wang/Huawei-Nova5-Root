p = "/home/commandprompt/k414-mod/ksu/shims414.c"
s = open(p).read()

start = s.find("void ksu_dbg(const char *fmt, ...)")
if start < 0:
    print("ksu_dbg not found")
else:
    # find the end of the function (first "\n}\n" after start)
    end = s.find("\n}\n", start)
    old = s[start:end + 3]
    new = '''char ksu_dbg_str[1024] = "";
module_param_string(ksu_dbg, ksu_dbg_str, sizeof(ksu_dbg_str), 0444);

void ksu_dbg(const char *fmt, ...)
{
    char buf[256];
    va_list args;
    int len;

    va_start(args, fmt);
    len = vsnprintf(buf, sizeof(buf), fmt, args);
    va_end(args);
    if (len > 0)
        strlcat(ksu_dbg_str, buf, sizeof(ksu_dbg_str));
}
'''
    s = s[:start] + new + s[end + 3:]
    open(p, "w").write(s)
    print("ksu_dbg replaced with module_param string")
    print(new)
