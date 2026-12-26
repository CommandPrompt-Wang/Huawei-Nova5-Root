#include <jni.h>
#include <android/log.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/system_properties.h>
#include "zygisk.hpp"

using namespace zygisk;

static JNIEnv *g_env = nullptr;
static char g_app_name[256];
static char g_server_name[256];

static void zlog(const char *fmt, ...)
{
    char buf[512];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    __android_log_print(ANDROID_LOG_INFO, "ZYGPROBE", "%s", buf);
    int fd = open("/data/local/tmp/zygprobe.log", O_WRONLY | O_CREAT | O_APPEND, 0666);
    if (fd >= 0) {
        write(fd, buf, strlen(buf));
        write(fd, "\n", 1);
        close(fd);
    }
}

static void get_name(JNIEnv *env, jstring js, char *out, size_t len)
{
    out[0] = 0;
    if (!env || !js)
        return;
    const char *s = env->GetStringUTFChars(js, nullptr);
    if (s) {
        snprintf(out, len, "%s", s);
        env->ReleaseStringUTFChars(js, s);
    }
}

class ProbeModule : public ModuleBase {
public:
    void onLoad(Api *api, JNIEnv *env) override
    {
        g_env = env;
        zlog("onLoad pid=%d", getpid());
    }
    void preAppSpecialize(AppSpecializeArgs *args) override
    {
        g_app_name[0] = 0;
        if (args)
            get_name(g_env, args->nice_name, g_app_name, sizeof(g_app_name));
        zlog("preApp pid=%d name=%s", getpid(), g_app_name);
    }
    void postAppSpecialize(const AppSpecializeArgs *args) override
    {
        zlog("postApp pid=%d name=%s", getpid(), g_app_name);
    }
    void preServerSpecialize(ServerSpecializeArgs *args) override
    {
        zlog("preServer pid=%d", getpid());
        int fd = open("/data/system/zygprobe_server.log", O_WRONLY | O_CREAT | O_APPEND, 0666);
        if (fd >= 0) {
            dprintf(fd, "preServer pid=%d\n", getpid());
            close(fd);
        }
        __system_property_set("zygprobe.server", "pre");
    }
    void postServerSpecialize(const ServerSpecializeArgs *args) override
    {
        zlog("postServer pid=%d", getpid());
        int fd = open("/data/system/zygprobe_server.log", O_WRONLY | O_CREAT | O_APPEND, 0666);
        if (fd >= 0) {
            dprintf(fd, "postServer pid=%d\n", getpid());
            close(fd);
        }
        __system_property_set("zygprobe.server", "post");
    }
};

REGISTER_ZYGISK_MODULE(ProbeModule)
