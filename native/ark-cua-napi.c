/*
 * ark-cua-napi.c — Zero-header in-process Node N-API addon for HarmonyOS PC CUA.
 *
 * Runs directly inside Electron's main EntryAbility process so HarmonyOS Input Kit
 * inherits the UI process access token (CONTROL_DEVICE) and can display the
 * OH_Input_RequestInjection dialog when needed.
 *
 * Compile:
 *   clang -O2 -Wall -Wextra -fPIC -shared -Wl,--allow-shlib-undefined \
 *     -o native/ark_cua_napi.node native/ark-cua-napi.c -ldl -lm
 */

#define _POSIX_C_SOURCE 200809L

#include <ctype.h>
#include <dlfcn.h>
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <time.h>

/* ── Minimal frozen Node N-API v1 ABI declarations (no external headers) ── */
typedef struct napi_env__ *napi_env;
typedef struct napi_value__ *napi_value;
typedef struct napi_callback_info__ *napi_callback_info;
typedef int napi_status;
typedef napi_value (*napi_callback)(napi_env env, napi_callback_info info);
typedef napi_value (*napi_addon_register_func)(napi_env env, napi_value exports);

typedef struct napi_module {
    int nm_version;
    unsigned int nm_flags;
    const char *nm_filename;
    napi_addon_register_func nm_register_func;
    const char *nm_modname;
    void *nm_priv;
    void *reserved[4];
} napi_module;

#define NAPI_AUTO_LENGTH ((size_t)-1)

extern void napi_module_register(napi_module *mod);
extern napi_status napi_create_function(
    napi_env env, const char *utf8name, size_t length,
    napi_callback cb, void *data, napi_value *result);
extern napi_status napi_set_named_property(
    napi_env env, napi_value object, const char *utf8name, napi_value value);
extern napi_status napi_get_cb_info(
    napi_env env, napi_callback_info cbinfo, size_t *argc,
    napi_value *argv, napi_value *this_arg, void **data);
extern napi_status napi_get_value_string_utf8(
    napi_env env, napi_value value, char *buf, size_t bufsize, size_t *result);
extern napi_status napi_create_string_utf8(
    napi_env env, const char *str, size_t length, napi_value *result);
extern napi_status napi_get_value_int32(napi_env env, napi_value value, int32_t *result);
extern napi_status napi_get_value_double(napi_env env, napi_value value, double *result);
extern napi_status napi_get_value_bool(napi_env env, napi_value value, int *result);

/* ── Official HarmonyOS Input Kit enum constants ── */
enum {
    ARK_MOUSE_ACTION_MOVE = 1,
    ARK_MOUSE_ACTION_BUTTON_DOWN = 2,
    ARK_MOUSE_ACTION_BUTTON_UP = 3,
    ARK_MOUSE_ACTION_AXIS_BEGIN = 4,
    ARK_MOUSE_ACTION_AXIS_UPDATE = 5,
    ARK_MOUSE_ACTION_AXIS_END = 6
};

enum {
    ARK_MOUSE_BUTTON_NONE = -1,
    ARK_MOUSE_BUTTON_LEFT = 0,
    ARK_MOUSE_BUTTON_MIDDLE = 1,
    ARK_MOUSE_BUTTON_RIGHT = 2
};

enum {
    ARK_MOUSE_AXIS_SCROLL_VERTICAL = 0,
    ARK_MOUSE_AXIS_SCROLL_HORIZONTAL = 1
};

enum {
    ARK_KEY_ACTION_DOWN = 1,
    ARK_KEY_ACTION_UP = 2
};

enum {
    ARK_INJECTION_UNAUTHORIZED = 0,
    ARK_INJECTION_AUTHORIZING = 1,
    ARK_INJECTION_AUTHORIZED = 2
};

typedef void (*Input_InjectAuthorizeCallback)(int32_t status);

typedef struct {
    void *h_input;
    void *h_display;

    /* libohinput.so */
    int32_t (*query_auth)(int32_t *status);
    int32_t (*request_injection)(Input_InjectAuthorizeCallback cb);
    void *(*create_mouse)(void);
    void (*destroy_mouse)(void **ev);
    void (*set_mouse_action)(void *ev, int32_t action);
    void (*set_mouse_button)(void *ev, int32_t button);
    void (*set_mouse_action_time)(void *ev, int64_t time_us);
    void (*set_mouse_display_id)(void *ev, int32_t display_id);
    void (*set_mouse_display_x)(void *ev, int32_t x);
    void (*set_mouse_display_y)(void *ev, int32_t y);
    void (*set_mouse_global_x)(void *ev, int32_t x);
    void (*set_mouse_global_y)(void *ev, int32_t y);
    void (*set_mouse_axis_type)(void *ev, int32_t axis_type);
    void (*set_mouse_axis_value)(void *ev, double axis_value);
    int32_t (*inject_mouse)(const void *ev);
    int32_t (*inject_mouse_global)(const void *ev);

    void *(*create_key)(void);
    void (*destroy_key)(void **ev);
    void (*set_key_action)(void *ev, int32_t action);
    void (*set_key_code)(void *ev, int32_t key_code);
    void (*set_key_action_time)(void *ev, int64_t time_us);
    int32_t (*inject_key)(const void *ev);

    /* libnative_display_manager.so */
    int32_t (*get_display_id)(uint64_t *id);
    int32_t (*get_display_width)(int32_t *w);
    int32_t (*get_display_height)(int32_t *h);
    int32_t (*get_display_vpr)(float *vpr);
    int32_t (*get_display_dpi)(int32_t *dpi);
} ArkLibs;

static ArkLibs g_libs = {0};
static volatile int32_t g_auth_callback_fired = 0;
static volatile int32_t g_auth_callback_status = -1;

/* Thread-safe callback: NEVER call N-API from the MMI IPC thread. */
static void on_inject_auth(int32_t status) {
    g_auth_callback_status = status;
    g_auth_callback_fired = 1;
}

static int64_t now_us(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) == 0) {
        return (int64_t)ts.tv_sec * 1000000LL + (int64_t)(ts.tv_nsec / 1000LL);
    }
    return 0;
}

static void msleep(int ms) {
    if (ms <= 0) return;
    struct timespec ts;
    ts.tv_sec = ms / 1000;
    ts.tv_nsec = (long)(ms % 1000) * 1000000L;
    nanosleep(&ts, NULL);
}

static napi_value make_str(napi_env env, const char *s) {
    napi_value out = NULL;
    napi_create_string_utf8(env, s ? s : "", NAPI_AUTO_LENGTH, &out);
    return out;
}

static napi_value make_err(napi_env env, const char *msg, int code) {
    char buf[512];
    if (code != 0) {
        snprintf(buf, sizeof(buf), "{\"ok\":false,\"error\":\"%s\",\"code\":%d}", msg, code);
    } else {
        snprintf(buf, sizeof(buf), "{\"ok\":false,\"error\":\"%s\"}", msg);
    }
    return make_str(env, buf);
}

static const char *auth_status_name(int32_t s) {
    switch (s) {
        case ARK_INJECTION_AUTHORIZED: return "AUTHORIZED";
        case ARK_INJECTION_AUTHORIZING: return "AUTHORIZING";
        case ARK_INJECTION_UNAUTHORIZED: return "UNAUTHORIZED";
        default: return "UNKNOWN";
    }
}

static int ensure_input_lib(const char **out_err) {
    if (g_libs.h_input) return 0;
    /* Intentionally never dlclose() so C++ IPC destructors never run prematurely. */
    g_libs.h_input = dlopen("/system/lib64/ndk/libohinput.so", RTLD_LAZY | RTLD_LOCAL);
    if (!g_libs.h_input) {
        *out_err = "dlopen libohinput.so failed";
        return -1;
    }
    g_libs.query_auth = dlsym(g_libs.h_input, "OH_Input_QueryAuthorizedStatus");
    g_libs.request_injection = dlsym(g_libs.h_input, "OH_Input_RequestInjection");
    g_libs.create_mouse = dlsym(g_libs.h_input, "OH_Input_CreateMouseEvent");
    g_libs.destroy_mouse = dlsym(g_libs.h_input, "OH_Input_DestroyMouseEvent");
    g_libs.set_mouse_action = dlsym(g_libs.h_input, "OH_Input_SetMouseEventAction");
    g_libs.set_mouse_button = dlsym(g_libs.h_input, "OH_Input_SetMouseEventButton");
    g_libs.set_mouse_action_time = dlsym(g_libs.h_input, "OH_Input_SetMouseEventActionTime");
    g_libs.set_mouse_display_id = dlsym(g_libs.h_input, "OH_Input_SetMouseEventDisplayId");
    g_libs.set_mouse_display_x = dlsym(g_libs.h_input, "OH_Input_SetMouseEventDisplayX");
    g_libs.set_mouse_display_y = dlsym(g_libs.h_input, "OH_Input_SetMouseEventDisplayY");
    g_libs.set_mouse_global_x = dlsym(g_libs.h_input, "OH_Input_SetMouseEventGlobalX");
    g_libs.set_mouse_global_y = dlsym(g_libs.h_input, "OH_Input_SetMouseEventGlobalY");
    g_libs.set_mouse_axis_type = dlsym(g_libs.h_input, "OH_Input_SetMouseEventAxisType");
    g_libs.set_mouse_axis_value = dlsym(g_libs.h_input, "OH_Input_SetMouseEventAxisValue");
    g_libs.inject_mouse = dlsym(g_libs.h_input, "OH_Input_InjectMouseEvent");
    g_libs.inject_mouse_global = dlsym(g_libs.h_input, "OH_Input_InjectMouseEventGlobal");

    g_libs.create_key = dlsym(g_libs.h_input, "OH_Input_CreateKeyEvent");
    g_libs.destroy_key = dlsym(g_libs.h_input, "OH_Input_DestroyKeyEvent");
    g_libs.set_key_action = dlsym(g_libs.h_input, "OH_Input_SetKeyEventAction");
    g_libs.set_key_code = dlsym(g_libs.h_input, "OH_Input_SetKeyEventKeyCode");
    g_libs.set_key_action_time = dlsym(g_libs.h_input, "OH_Input_SetKeyEventActionTime");
    g_libs.inject_key = dlsym(g_libs.h_input, "OH_Input_InjectKeyEvent");

    if (!g_libs.create_mouse || !g_libs.destroy_mouse || !g_libs.set_mouse_action ||
        (!g_libs.inject_mouse_global && !g_libs.inject_mouse)) {
        *out_err = "Missing required OH_Input mouse symbols";
        return -2;
    }
    return 0;
}

static int ensure_display_lib(const char **out_err) {
    if (g_libs.h_display) return 0;
    g_libs.h_display = dlopen("/system/lib64/ndk/libnative_display_manager.so", RTLD_LAZY | RTLD_LOCAL);
    if (!g_libs.h_display) {
        *out_err = "dlopen libnative_display_manager.so failed";
        return -1;
    }
    g_libs.get_display_id = dlsym(g_libs.h_display, "OH_NativeDisplayManager_GetDefaultDisplayId");
    g_libs.get_display_width = dlsym(g_libs.h_display, "OH_NativeDisplayManager_GetDefaultDisplayWidth");
    g_libs.get_display_height = dlsym(g_libs.h_display, "OH_NativeDisplayManager_GetDefaultDisplayHeight");
    g_libs.get_display_vpr = dlsym(g_libs.h_display, "OH_NativeDisplayManager_GetDefaultDisplayVirtualPixelRatio");
    g_libs.get_display_dpi = dlsym(g_libs.h_display, "OH_NativeDisplayManager_GetDefaultDisplayDensityDpi");
    return 0;
}

typedef struct {
    uint64_t display_id;
    int32_t phys_w;
    int32_t phys_h;
    int32_t log_w;
    int32_t log_h;
    int32_t dpi;
    float vpr;
} DisplayInfo;

static int get_display_info(DisplayInfo *out, const char **out_err) {
    memset(out, 0, sizeof(*out));
    out->vpr = 1.0f;
    if (ensure_display_lib(out_err) != 0) return -1;
    if (g_libs.get_display_id) g_libs.get_display_id(&out->display_id);
    if (g_libs.get_display_width) g_libs.get_display_width(&out->phys_w);
    if (g_libs.get_display_height) g_libs.get_display_height(&out->phys_h);
    if (g_libs.get_display_vpr) {
        float v = 0.0f;
        if (g_libs.get_display_vpr(&v) == 0 && v > 0.1f) out->vpr = v;
    }
    if (g_libs.get_display_dpi) g_libs.get_display_dpi(&out->dpi);
    out->log_w = (int32_t)lroundf((float)out->phys_w / out->vpr);
    out->log_h = (int32_t)lroundf((float)out->phys_h / out->vpr);
    return 0;
}

static int32_t to_logical(double raw_v, int is_physical) {
    if (!is_physical) return (int32_t)lround(raw_v);
    DisplayInfo di;
    const char *err = NULL;
    if (get_display_info(&di, &err) != 0 || di.vpr <= 0.1f) return (int32_t)lround(raw_v);
    return (int32_t)lround(raw_v / (double)di.vpr);
}

static int query_auth_status(int32_t *out_status) {
    *out_status = -1;
    if (!g_libs.query_auth) return -1;
    int32_t st = -1;
    int32_t rc = g_libs.query_auth(&st);
    if (rc == 0) *out_status = st;
    if (g_auth_callback_fired && g_auth_callback_status == ARK_INJECTION_AUTHORIZED) {
        *out_status = ARK_INJECTION_AUTHORIZED;
    }
    return rc;
}

static int send_mouse(int32_t action, int32_t button, int32_t x, int32_t y, int32_t axis_type, double axis_val) {
    void *ev = g_libs.create_mouse();
    if (!ev) return -1;
    g_libs.set_mouse_action(ev, action);
    if (g_libs.set_mouse_button) g_libs.set_mouse_button(ev, button);
    if (g_libs.set_mouse_action_time) g_libs.set_mouse_action_time(ev, now_us());
    if (g_libs.set_mouse_display_id) g_libs.set_mouse_display_id(ev, 0);
    if (g_libs.set_mouse_display_x) g_libs.set_mouse_display_x(ev, x);
    if (g_libs.set_mouse_display_y) g_libs.set_mouse_display_y(ev, y);
    if (g_libs.set_mouse_global_x) g_libs.set_mouse_global_x(ev, x);
    if (g_libs.set_mouse_global_y) g_libs.set_mouse_global_y(ev, y);
    if (axis_type >= 0 && g_libs.set_mouse_axis_type && g_libs.set_mouse_axis_value) {
        g_libs.set_mouse_axis_type(ev, axis_type);
        g_libs.set_mouse_axis_value(ev, axis_val);
    }
    int32_t rc = g_libs.inject_mouse_global ? g_libs.inject_mouse_global(ev) : g_libs.inject_mouse(ev);
    g_libs.destroy_mouse(&ev);
    return rc;
}

static int send_key(int32_t action, int32_t keycode) {
    if (!g_libs.create_key || !g_libs.destroy_key || !g_libs.set_key_action ||
        !g_libs.set_key_code || !g_libs.inject_key) {
        return -2;
    }
    void *ev = g_libs.create_key();
    if (!ev) return -1;
    g_libs.set_key_action(ev, action);
    g_libs.set_key_code(ev, keycode);
    if (g_libs.set_key_action_time) g_libs.set_key_action_time(ev, now_us());
    int32_t rc = g_libs.inject_key(ev);
    g_libs.destroy_key(&ev);
    return rc;
}

static int lookup_keycode(const char *name) {
    if (!name || !*name) return -1;
    char *end = NULL;
    long num = strtol(name, &end, 10);
    if (end && *end == '\0' && num >= 0 && num < 10000) return (int)num;
    if (name[1] == '\0') {
        unsigned char c = (unsigned char)name[0];
        if (c >= '0' && c <= '9') return 2000 + (c - '0');
        if (c >= 'a' && c <= 'z') return 2017 + (c - 'a');
        if (c >= 'A' && c <= 'Z') return 2017 + (c - 'A');
        switch (c) {
            case ',': return 2043;
            case '.': return 2044;
            case ' ': return 2050;
            case '`': return 2056;
            case '-': return 2057;
            case '=': return 2058;
            case '[': return 2059;
            case ']': return 2060;
            case '\\': return 2061;
            case ';': return 2062;
            case '\'': return 2063;
            case '/': return 2064;
            default: break;
        }
    }
    if (strcasecmp(name, "up") == 0) return 2012;
    if (strcasecmp(name, "down") == 0) return 2013;
    if (strcasecmp(name, "left") == 0) return 2014;
    if (strcasecmp(name, "right") == 0) return 2015;
    if (strcasecmp(name, "alt") == 0 || strcasecmp(name, "alt_left") == 0) return 2045;
    if (strcasecmp(name, "alt_right") == 0) return 2046;
    if (strcasecmp(name, "shift") == 0 || strcasecmp(name, "shift_left") == 0) return 2047;
    if (strcasecmp(name, "shift_right") == 0) return 2048;
    if (strcasecmp(name, "tab") == 0) return 2049;
    if (strcasecmp(name, "space") == 0) return 2050;
    if (strcasecmp(name, "enter") == 0 || strcasecmp(name, "return") == 0) return 2054;
    if (strcasecmp(name, "backspace") == 0 || strcasecmp(name, "del") == 0) return 2055;
    if (strcasecmp(name, "grave") == 0) return 2056;
    if (strcasecmp(name, "minus") == 0) return 2057;
    if (strcasecmp(name, "equal") == 0 || strcasecmp(name, "equals") == 0) return 2058;
    if (strcasecmp(name, "comma") == 0) return 2043;
    if (strcasecmp(name, "period") == 0) return 2044;
    if (strcasecmp(name, "slash") == 0) return 2064;
    if (strcasecmp(name, "page_up") == 0 || strcasecmp(name, "pageup") == 0) return 2068;
    if (strcasecmp(name, "page_down") == 0 || strcasecmp(name, "pagedown") == 0) return 2069;
    if (strcasecmp(name, "esc") == 0 || strcasecmp(name, "escape") == 0) return 2070;
    if (strcasecmp(name, "delete") == 0 || strcasecmp(name, "forward_del") == 0) return 2071;
    if (strcasecmp(name, "ctrl") == 0 || strcasecmp(name, "control") == 0 || strcasecmp(name, "ctrl_left") == 0) return 2072;
    if (strcasecmp(name, "ctrl_right") == 0) return 2073;
    if (strcasecmp(name, "caps_lock") == 0 || strcasecmp(name, "capslock") == 0) return 2074;
    if (strcasecmp(name, "meta") == 0 || strcasecmp(name, "super") == 0 || strcasecmp(name, "win") == 0 ||
        strcasecmp(name, "cmd") == 0 || strcasecmp(name, "harmony") == 0 || strcasecmp(name, "meta_left") == 0) return 2076;
    if (strcasecmp(name, "meta_right") == 0) return 2077;
    if (strcasecmp(name, "home") == 0) return 2081;
    if (strcasecmp(name, "end") == 0) return 2082;
    if ((name[0] == 'f' || name[0] == 'F') && isdigit((unsigned char)name[1])) {
        int fn = atoi(name + 1);
        if (fn >= 1 && fn <= 12) return 2089 + fn;
    }
    return -1;
}

static int ascii_to_key(unsigned char c, int *need_shift) {
    *need_shift = 0;
    if (c >= '0' && c <= '9') return 2000 + (c - '0');
    if (c >= 'a' && c <= 'z') return 2017 + (c - 'a');
    if (c >= 'A' && c <= 'Z') { *need_shift = 1; return 2017 + (c - 'A'); }
    switch (c) {
        case ' ': return 2050;
        case '\t': return 2049;
        case '\n': case '\r': return 2054;
        case ',': return 2043;
        case '<': *need_shift = 1; return 2043;
        case '.': return 2044;
        case '>': *need_shift = 1; return 2044;
        case '`': return 2056;
        case '~': *need_shift = 1; return 2056;
        case '-': return 2057;
        case '_': *need_shift = 1; return 2057;
        case '=': return 2058;
        case '+': *need_shift = 1; return 2058;
        case '[': return 2059;
        case '{': *need_shift = 1; return 2059;
        case ']': return 2060;
        case '}': *need_shift = 1; return 2060;
        case '\\': return 2061;
        case '|': *need_shift = 1; return 2061;
        case ';': return 2062;
        case ':': *need_shift = 1; return 2062;
        case '\'': return 2063;
        case '"': *need_shift = 1; return 2063;
        case '/': return 2064;
        case '?': *need_shift = 1; return 2064;
        case '!': *need_shift = 1; return 2001;
        case '@': *need_shift = 1; return 2002;
        case '#': *need_shift = 1; return 2003;
        case '$': *need_shift = 1; return 2004;
        case '%': *need_shift = 1; return 2005;
        case '^': *need_shift = 1; return 2006;
        case '&': *need_shift = 1; return 2007;
        case '*': *need_shift = 1; return 2008;
        case '(': *need_shift = 1; return 2009;
        case ')': *need_shift = 1; return 2000;
        default: return -1;
    }
}

static napi_value js_info(napi_env env, napi_callback_info info) {
    (void)info;
    DisplayInfo di;
    const char *err = NULL;
    if (get_display_info(&di, &err) != 0) return make_err(env, err ? err : "display info failed", -1);
    int32_t auth_st = -1;
    if (ensure_input_lib(&err) == 0) {
        query_auth_status(&auth_st);
    }
    char buf[512];
    snprintf(buf, sizeof(buf),
             "{\"ok\":true,\"via\":\"napi\",\"displayId\":%llu,\"physicalWidth\":%d,\"physicalHeight\":%d,"
             "\"logicalWidth\":%d,\"logicalHeight\":%d,\"virtualPixelRatio\":%.4f,"
             "\"densityDpi\":%d,\"injectionStatus\":\"%s\",\"injectionCode\":%d,\"callbackFired\":%s}",
             (unsigned long long)di.display_id, di.phys_w, di.phys_h,
             di.log_w, di.log_h, di.vpr, di.dpi,
             auth_status_name(auth_st), auth_st,
             g_auth_callback_fired ? "true" : "false");
    return make_str(env, buf);
}

static napi_value js_request_auth_start(napi_env env, napi_callback_info info) {
    (void)info;
    const char *err = NULL;
    if (ensure_input_lib(&err) != 0) return make_err(env, err, -1);
    int32_t st = -1;
    query_auth_status(&st);
    if (st == ARK_INJECTION_AUTHORIZED) {
        return make_str(env, "{\"ok\":true,\"via\":\"napi\",\"started\":false,\"status\":\"AUTHORIZED\",\"code\":2}");
    }
    if (!g_libs.request_injection) {
        return make_err(env, "OH_Input_RequestInjection unavailable", -1);
    }
    g_auth_callback_fired = 0;
    g_auth_callback_status = -1;
    int32_t rc = g_libs.request_injection(on_inject_auth);
    if (rc != 0) {
        return make_err(env, "OH_Input_RequestInjection failed", rc);
    }
    query_auth_status(&st);
    char buf[256];
    snprintf(buf, sizeof(buf),
             "{\"ok\":true,\"via\":\"napi\",\"started\":true,\"status\":\"%s\",\"code\":%d}",
             auth_status_name(st), st);
    return make_str(env, buf);
}

static napi_value js_move(napi_env env, napi_callback_info info) {
    size_t argc = 3;
    napi_value argv[3] = {0};
    napi_get_cb_info(env, info, &argc, argv, NULL, NULL);
    if (argc < 2) return make_err(env, "move(x, y, [isPhysical])", 0);
    double rx = 0, ry = 0;
    int is_phys = 0;
    napi_get_value_double(env, argv[0], &rx);
    napi_get_value_double(env, argv[1], &ry);
    if (argc >= 3) napi_get_value_bool(env, argv[2], &is_phys);
    const char *err = NULL;
    if (ensure_input_lib(&err) != 0) return make_err(env, err, -1);
    int32_t x = to_logical(rx, is_phys);
    int32_t y = to_logical(ry, is_phys);
    int32_t rc = send_mouse(ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_NONE, x, y, -1, 0.0);
    if (rc != 0) return make_err(env, "Mouse move injection failed", rc);
    char buf[160];
    snprintf(buf, sizeof(buf), "{\"ok\":true,\"via\":\"napi\",\"action\":\"move\",\"x\":%d,\"y\":%d}", x, y);
    return make_str(env, buf);
}

static napi_value js_click(napi_env env, napi_callback_info info) {
    size_t argc = 5;
    napi_value argv[5] = {0};
    napi_get_cb_info(env, info, &argc, argv, NULL, NULL);
    if (argc < 2) return make_err(env, "click(x, y, [button], [count], [isPhysical])", 0);
    double rx = 0, ry = 0;
    char btn_name[32] = "left";
    int32_t count = 1;
    int is_phys = 0;
    napi_get_value_double(env, argv[0], &rx);
    napi_get_value_double(env, argv[1], &ry);
    if (argc >= 3) {
        size_t len = 0;
        napi_get_value_string_utf8(env, argv[2], btn_name, sizeof(btn_name), &len);
    }
    if (argc >= 4) napi_get_value_int32(env, argv[3], &count);
    if (argc >= 5) napi_get_value_bool(env, argv[4], &is_phys);
    if (count < 1) count = 1;
    if (count > 5) count = 5;

    int32_t button = ARK_MOUSE_BUTTON_LEFT;
    if (strcasecmp(btn_name, "right") == 0) button = ARK_MOUSE_BUTTON_RIGHT;
    else if (strcasecmp(btn_name, "middle") == 0) button = ARK_MOUSE_BUTTON_MIDDLE;

    const char *err = NULL;
    if (ensure_input_lib(&err) != 0) return make_err(env, err, -1);
    int32_t x = to_logical(rx, is_phys);
    int32_t y = to_logical(ry, is_phys);

    int32_t rc = send_mouse(ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_NONE, x, y, -1, 0.0);
    if (rc != 0) return make_err(env, "Click pre-move injection failed", rc);
    msleep(25);
    for (int32_t i = 0; i < count; i++) {
        rc = send_mouse(ARK_MOUSE_ACTION_BUTTON_DOWN, button, x, y, -1, 0.0);
        if (rc != 0) return make_err(env, "Mouse button down injection failed", rc);
        msleep(35);
        rc = send_mouse(ARK_MOUSE_ACTION_BUTTON_UP, button, x, y, -1, 0.0);
        if (rc != 0) return make_err(env, "Mouse button up injection failed", rc);
        if (i + 1 < count) msleep(60);
    }
    char buf[200];
    snprintf(buf, sizeof(buf),
             "{\"ok\":true,\"via\":\"napi\",\"action\":\"click\",\"x\":%d,\"y\":%d,\"button\":\"%s\",\"count\":%d}",
             x, y, btn_name, count);
    return make_str(env, buf);
}

static napi_value js_drag(napi_env env, napi_callback_info info) {
    size_t argc = 7;
    napi_value argv[7] = {0};
    napi_get_cb_info(env, info, &argc, argv, NULL, NULL);
    if (argc < 4) return make_err(env, "drag(x1, y1, x2, y2, [steps], [durationMs], [isPhysical])", 0);
    double rx1 = 0, ry1 = 0, rx2 = 0, ry2 = 0;
    int32_t steps = 12, duration_ms = 240;
    int is_phys = 0;
    napi_get_value_double(env, argv[0], &rx1);
    napi_get_value_double(env, argv[1], &ry1);
    napi_get_value_double(env, argv[2], &rx2);
    napi_get_value_double(env, argv[3], &ry2);
    if (argc >= 5) napi_get_value_int32(env, argv[4], &steps);
    if (argc >= 6) napi_get_value_int32(env, argv[5], &duration_ms);
    if (argc >= 7) napi_get_value_bool(env, argv[6], &is_phys);
    if (steps < 2) steps = 2;
    if (steps > 60) steps = 60;
    if (duration_ms < 20) duration_ms = 20;

    const char *err = NULL;
    if (ensure_input_lib(&err) != 0) return make_err(env, err, -1);
    int32_t x1 = to_logical(rx1, is_phys);
    int32_t y1 = to_logical(ry1, is_phys);
    int32_t x2 = to_logical(rx2, is_phys);
    int32_t y2 = to_logical(ry2, is_phys);

    int32_t rc = send_mouse(ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_NONE, x1, y1, -1, 0.0);
    if (rc != 0) return make_err(env, "Drag start move failed", rc);
    msleep(20);
    rc = send_mouse(ARK_MOUSE_ACTION_BUTTON_DOWN, ARK_MOUSE_BUTTON_LEFT, x1, y1, -1, 0.0);
    if (rc != 0) return make_err(env, "Drag button down failed", rc);

    int32_t step_ms = duration_ms / steps;
    if (step_ms < 5) step_ms = 5;
    for (int32_t i = 1; i <= steps; i++) {
        double t = (double)i / (double)steps;
        int32_t cx = (int32_t)lround((double)x1 + (double)(x2 - x1) * t);
        int32_t cy = (int32_t)lround((double)y1 + (double)(y2 - y1) * t);
        msleep(step_ms);
        rc = send_mouse(ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_LEFT, cx, cy, -1, 0.0);
        if (rc != 0) {
            send_mouse(ARK_MOUSE_ACTION_BUTTON_UP, ARK_MOUSE_BUTTON_LEFT, cx, cy, -1, 0.0);
            return make_err(env, "Drag move step failed", rc);
        }
    }
    msleep(20);
    rc = send_mouse(ARK_MOUSE_ACTION_BUTTON_UP, ARK_MOUSE_BUTTON_LEFT, x2, y2, -1, 0.0);
    if (rc != 0) return make_err(env, "Drag button up failed", rc);

    char buf[220];
    snprintf(buf, sizeof(buf),
             "{\"ok\":true,\"via\":\"napi\",\"action\":\"drag\",\"x1\":%d,\"y1\":%d,\"x2\":%d,\"y2\":%d,\"steps\":%d}",
             x1, y1, x2, y2, steps);
    return make_str(env, buf);
}

static napi_value js_scroll(napi_env env, napi_callback_info info) {
    size_t argc = 5;
    napi_value argv[5] = {0};
    napi_get_cb_info(env, info, &argc, argv, NULL, NULL);
    if (argc < 3) return make_err(env, "scroll(x, y, delta, [axis], [isPhysical])", 0);
    double rx = 0, ry = 0, delta = 0;
    char axis_name[32] = "vertical";
    int is_phys = 0;
    napi_get_value_double(env, argv[0], &rx);
    napi_get_value_double(env, argv[1], &ry);
    napi_get_value_double(env, argv[2], &delta);
    if (argc >= 4) {
        size_t len = 0;
        napi_get_value_string_utf8(env, argv[3], axis_name, sizeof(axis_name), &len);
    }
    if (argc >= 5) napi_get_value_bool(env, argv[4], &is_phys);
    int32_t axis = (strcasecmp(axis_name, "horizontal") == 0)
        ? ARK_MOUSE_AXIS_SCROLL_HORIZONTAL
        : ARK_MOUSE_AXIS_SCROLL_VERTICAL;

    const char *err = NULL;
    if (ensure_input_lib(&err) != 0) return make_err(env, err, -1);
    int32_t x = to_logical(rx, is_phys);
    int32_t y = to_logical(ry, is_phys);
    int32_t rc = send_mouse(ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_NONE, x, y, -1, 0.0);
    if (rc != 0) return make_err(env, "Scroll pre-move failed", rc);
    msleep(15);
    rc = send_mouse(ARK_MOUSE_ACTION_AXIS_BEGIN, ARK_MOUSE_BUTTON_NONE, x, y, axis, 0.0);
    if (rc != 0) return make_err(env, "Scroll axis begin failed", rc);
    rc = send_mouse(ARK_MOUSE_ACTION_AXIS_UPDATE, ARK_MOUSE_BUTTON_NONE, x, y, axis, delta);
    if (rc != 0) {
        send_mouse(ARK_MOUSE_ACTION_AXIS_END, ARK_MOUSE_BUTTON_NONE, x, y, axis, 0.0);
        return make_err(env, "Scroll axis update failed", rc);
    }
    msleep(15);
    send_mouse(ARK_MOUSE_ACTION_AXIS_END, ARK_MOUSE_BUTTON_NONE, x, y, axis, 0.0);
    char buf[200];
    snprintf(buf, sizeof(buf),
             "{\"ok\":true,\"via\":\"napi\",\"action\":\"scroll\",\"x\":%d,\"y\":%d,\"delta\":%.2f,\"axis\":\"%s\"}",
             x, y, delta, (axis == ARK_MOUSE_AXIS_SCROLL_HORIZONTAL) ? "horizontal" : "vertical");
    return make_str(env, buf);
}

static napi_value js_key(napi_env env, napi_callback_info info) {
    size_t argc = 1;
    napi_value argv[1] = {0};
    napi_get_cb_info(env, info, &argc, argv, NULL, NULL);
    if (argc < 1) return make_err(env, "key(combo)", 0);
    char combo[256] = {0};
    size_t len = 0;
    napi_get_value_string_utf8(env, argv[0], combo, sizeof(combo), &len);

    const char *err = NULL;
    if (ensure_input_lib(&err) != 0) return make_err(env, err, -1);

    char copy[256];
    strncpy(copy, combo, sizeof(copy) - 1);
    copy[sizeof(copy) - 1] = '\0';

    int codes[8];
    int ncodes = 0;
    char *tok = strtok(copy, "+");
    while (tok && ncodes < 8) {
        while (*tok == ' ' || *tok == '\t') tok++;
        int kc = lookup_keycode(tok);
        if (kc < 0) return make_err(env, "Unknown key name in combo", -1);
        codes[ncodes++] = kc;
        tok = strtok(NULL, "+");
    }
    if (ncodes == 0) return make_err(env, "Empty key combo", -1);

    for (int i = 0; i < ncodes; i++) {
        int32_t rc = send_key(ARK_KEY_ACTION_DOWN, codes[i]);
        if (rc != 0) {
            for (int j = i - 1; j >= 0; j--) send_key(ARK_KEY_ACTION_UP, codes[j]);
            return make_err(env, "Key down injection failed", rc);
        }
        msleep(20);
    }
    msleep(25);
    for (int i = ncodes - 1; i >= 0; i--) {
        send_key(ARK_KEY_ACTION_UP, codes[i]);
        msleep(15);
    }
    char buf[320];
    snprintf(buf, sizeof(buf), "{\"ok\":true,\"via\":\"napi\",\"action\":\"key\",\"keys\":%d}", ncodes);
    return make_str(env, buf);
}

static napi_value js_type(napi_env env, napi_callback_info info) {
    size_t argc = 1;
    napi_value argv[1] = {0};
    napi_get_cb_info(env, info, &argc, argv, NULL, NULL);
    if (argc < 1) return make_err(env, "type(text)", 0);
    char text[2048] = {0};
    size_t len = 0;
    napi_get_value_string_utf8(env, argv[0], text, sizeof(text), &len);

    const char *err = NULL;
    if (ensure_input_lib(&err) != 0) return make_err(env, err, -1);

    int typed = 0, skipped = 0;
    for (const unsigned char *p = (const unsigned char *)text; *p; p++) {
        int need_shift = 0;
        int kc = ascii_to_key(*p, &need_shift);
        if (kc < 0) { skipped++; continue; }
        if (need_shift) {
            if (send_key(ARK_KEY_ACTION_DOWN, 2047) != 0) return make_err(env, "Shift down failed", -1);
            msleep(12);
        }
        int32_t rc = send_key(ARK_KEY_ACTION_DOWN, kc);
        if (rc != 0) {
            if (need_shift) send_key(ARK_KEY_ACTION_UP, 2047);
            return make_err(env, "Key down failed during type", rc);
        }
        msleep(15);
        send_key(ARK_KEY_ACTION_UP, kc);
        if (need_shift) {
            msleep(12);
            send_key(ARK_KEY_ACTION_UP, 2047);
        }
        msleep(18);
        typed++;
    }
    char buf[160];
    snprintf(buf, sizeof(buf), "{\"ok\":true,\"via\":\"napi\",\"action\":\"type\",\"typed\":%d,\"skipped\":%d}", typed, skipped);
    return make_str(env, buf);
}

static void export_fn(napi_env env, napi_value exports, const char *name, napi_callback cb) {
    napi_value fn = NULL;
    napi_create_function(env, name, NAPI_AUTO_LENGTH, cb, NULL, &fn);
    napi_set_named_property(env, exports, name, fn);
}

static napi_value Init(napi_env env, napi_value exports) {
    export_fn(env, exports, "info", js_info);
    export_fn(env, exports, "requestAuthStart", js_request_auth_start);
    export_fn(env, exports, "move", js_move);
    export_fn(env, exports, "click", js_click);
    export_fn(env, exports, "drag", js_drag);
    export_fn(env, exports, "scroll", js_scroll);
    export_fn(env, exports, "key", js_key);
    export_fn(env, exports, "type", js_type);
    return exports;
}

static napi_module g_module = {
    1, 0, __FILE__, Init, "ark_cua_napi", NULL, {0}
};

__attribute__((constructor))
static void register_ark_cua_napi(void) {
    napi_module_register(&g_module);
}
