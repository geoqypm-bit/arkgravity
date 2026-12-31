/*
 * ark-cua.c — Zero-header native HarmonyOS PC Computer Use Agent executor.
 *
 * Dynamically loads official HarmonyOS NDK libraries from /system/lib64/ndk/
 * via dlopen(), requiring no external SDK headers to compile on-device with clang.
 *
 * Compile:
 *   clang -O2 -Wall -Wextra -fPIE -pie -o native/ark-cua.bin native/ark-cua.c -ldl
 */

#define _POSIX_C_SOURCE 200809L

#include <ctype.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

/* Official HarmonyOS Input Kit enum constants (oh_input_manager.h) */
enum {
    ARK_MOUSE_ACTION_CANCEL = 0,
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
    ARK_KEY_ACTION_CANCEL = 0,
    ARK_KEY_ACTION_DOWN = 1,
    ARK_KEY_ACTION_UP = 2
};

enum {
    ARK_INJECTION_UNAUTHORIZED = 0,
    ARK_INJECTION_AUTHORIZING = 1,
    ARK_INJECTION_AUTHORIZED = 2
};

typedef struct Image_MimeType {
    char *data;
    size_t size;
} Image_MimeType;

typedef void (*Input_InjectAuthorizeCallback)(int32_t status);

/* Function pointer structs for dlopen'd NDK libraries */
typedef struct {
    void *h_input;
    void *h_display;
    void *h_packer;
    void *h_pixelmap;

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
    int32_t (*capture_screen)(uint32_t display_id, void **pixelmap);

    /* libimage_packer.so */
    int32_t (*packer_create)(void **packer);
    int32_t (*packer_release)(void *packer);
    int32_t (*packer_pack_to_file)(void *packer, void *opts, void *pixelmap, int32_t fd);
    int32_t (*pack_opts_create)(void **opts);
    int32_t (*pack_opts_release)(void *opts);
    int32_t (*pack_opts_set_mime)(void *opts, const Image_MimeType *mime);
    int32_t (*pack_opts_set_quality)(void *opts, uint32_t quality);

    /* libpixelmap.so */
    int32_t (*pixelmap_release)(void *pixelmap);
} ArkLibs;

static volatile int32_t g_auth_callback_fired = 0;
static volatile int32_t g_auth_callback_status = -1;

static void on_inject_auth(int32_t status) {
    g_auth_callback_status = status;
    g_auth_callback_fired = 1;
}

static void json_print_escaped(const char *s) {
    putchar('"');
    for (; s && *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') {
            putchar('\\');
            putchar(c);
        } else if (c == '\n') {
            fputs("\\n", stdout);
        } else if (c == '\r') {
            fputs("\\r", stdout);
        } else if (c == '\t') {
            fputs("\\t", stdout);
        } else if (c < 0x20) {
            printf("\\u%04x", c);
        } else {
            putchar(c);
        }
    }
    putchar('"');
}

static void print_error(const char *msg, int code) {
    fputs("{\"ok\":false,\"error\":", stdout);
    json_print_escaped(msg);
    if (code != 0) {
        printf(",\"code\":%d", code);
    }
    puts("}");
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

static int load_input_lib(ArkLibs *L) {
    if (L->h_input) return 0;
    L->h_input = dlopen("/system/lib64/ndk/libohinput.so", RTLD_LAZY | RTLD_LOCAL);
    if (!L->h_input) {
        print_error(dlerror() ? dlerror() : "dlopen libohinput.so failed", -1);
        return -1;
    }
    L->query_auth = dlsym(L->h_input, "OH_Input_QueryAuthorizedStatus");
    L->request_injection = dlsym(L->h_input, "OH_Input_RequestInjection");
    L->create_mouse = dlsym(L->h_input, "OH_Input_CreateMouseEvent");
    L->destroy_mouse = dlsym(L->h_input, "OH_Input_DestroyMouseEvent");
    L->set_mouse_action = dlsym(L->h_input, "OH_Input_SetMouseEventAction");
    L->set_mouse_button = dlsym(L->h_input, "OH_Input_SetMouseEventButton");
    L->set_mouse_action_time = dlsym(L->h_input, "OH_Input_SetMouseEventActionTime");
    L->set_mouse_display_id = dlsym(L->h_input, "OH_Input_SetMouseEventDisplayId");
    L->set_mouse_display_x = dlsym(L->h_input, "OH_Input_SetMouseEventDisplayX");
    L->set_mouse_display_y = dlsym(L->h_input, "OH_Input_SetMouseEventDisplayY");
    L->set_mouse_global_x = dlsym(L->h_input, "OH_Input_SetMouseEventGlobalX");
    L->set_mouse_global_y = dlsym(L->h_input, "OH_Input_SetMouseEventGlobalY");
    L->set_mouse_axis_type = dlsym(L->h_input, "OH_Input_SetMouseEventAxisType");
    L->set_mouse_axis_value = dlsym(L->h_input, "OH_Input_SetMouseEventAxisValue");
    L->inject_mouse = dlsym(L->h_input, "OH_Input_InjectMouseEvent");
    L->inject_mouse_global = dlsym(L->h_input, "OH_Input_InjectMouseEventGlobal");

    L->create_key = dlsym(L->h_input, "OH_Input_CreateKeyEvent");
    L->destroy_key = dlsym(L->h_input, "OH_Input_DestroyKeyEvent");
    L->set_key_action = dlsym(L->h_input, "OH_Input_SetKeyEventAction");
    L->set_key_code = dlsym(L->h_input, "OH_Input_SetKeyEventKeyCode");
    L->set_key_action_time = dlsym(L->h_input, "OH_Input_SetKeyEventActionTime");
    L->inject_key = dlsym(L->h_input, "OH_Input_InjectKeyEvent");

    if (!L->create_mouse || !L->destroy_mouse || !L->set_mouse_action ||
        (!L->inject_mouse_global && !L->inject_mouse)) {
        print_error("Missing required OH_Input mouse symbols", -2);
        return -1;
    }
    return 0;
}

static int load_display_lib(ArkLibs *L) {
    if (L->h_display) return 0;
    L->h_display = dlopen("/system/lib64/ndk/libnative_display_manager.so", RTLD_LAZY | RTLD_LOCAL);
    if (!L->h_display) {
        print_error(dlerror() ? dlerror() : "dlopen libnative_display_manager.so failed", -1);
        return -1;
    }
    L->get_display_id = dlsym(L->h_display, "OH_NativeDisplayManager_GetDefaultDisplayId");
    L->get_display_width = dlsym(L->h_display, "OH_NativeDisplayManager_GetDefaultDisplayWidth");
    L->get_display_height = dlsym(L->h_display, "OH_NativeDisplayManager_GetDefaultDisplayHeight");
    L->get_display_vpr = dlsym(L->h_display, "OH_NativeDisplayManager_GetDefaultDisplayVirtualPixelRatio");
    L->get_display_dpi = dlsym(L->h_display, "OH_NativeDisplayManager_GetDefaultDisplayDensityDpi");
    L->capture_screen = dlsym(L->h_display, "OH_NativeDisplayManager_CaptureScreenPixelmap");
    return 0;
}

static int load_image_libs(ArkLibs *L) {
    if (L->h_packer && L->h_pixelmap) return 0;
    L->h_packer = dlopen("/system/lib64/ndk/libimage_packer.so", RTLD_LAZY | RTLD_LOCAL);
    if (!L->h_packer) {
        print_error(dlerror() ? dlerror() : "dlopen libimage_packer.so failed", -1);
        return -1;
    }
    L->h_pixelmap = dlopen("/system/lib64/ndk/libpixelmap.so", RTLD_LAZY | RTLD_LOCAL);
    if (!L->h_pixelmap) {
        print_error(dlerror() ? dlerror() : "dlopen libpixelmap.so failed", -1);
        return -1;
    }
    L->packer_create = dlsym(L->h_packer, "OH_ImagePackerNative_Create");
    L->packer_release = dlsym(L->h_packer, "OH_ImagePackerNative_Release");
    L->packer_pack_to_file = dlsym(L->h_packer, "OH_ImagePackerNative_PackToFileFromPixelmap");
    L->pack_opts_create = dlsym(L->h_packer, "OH_PackingOptions_Create");
    L->pack_opts_release = dlsym(L->h_packer, "OH_PackingOptions_Release");
    L->pack_opts_set_mime = dlsym(L->h_packer, "OH_PackingOptions_SetMimeType");
    L->pack_opts_set_quality = dlsym(L->h_packer, "OH_PackingOptions_SetQuality");
    L->pixelmap_release = dlsym(L->h_pixelmap, "OH_PixelmapNative_Release");

    if (!L->packer_create || !L->packer_release || !L->packer_pack_to_file ||
        !L->pack_opts_create || !L->pack_opts_release || !L->pack_opts_set_mime ||
        !L->pixelmap_release) {
        print_error("Missing required OH_ImagePacker / OH_Pixelmap symbols", -2);
        return -1;
    }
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

static int get_display_info(ArkLibs *L, DisplayInfo *out) {
    memset(out, 0, sizeof(*out));
    out->vpr = 1.0f;
    if (load_display_lib(L) != 0) return -1;
    if (L->get_display_id) L->get_display_id(&out->display_id);
    if (L->get_display_width) L->get_display_width(&out->phys_w);
    if (L->get_display_height) L->get_display_height(&out->phys_h);
    if (L->get_display_vpr) {
        float v = 0.0f;
        if (L->get_display_vpr(&v) == 0 && v > 0.1f) out->vpr = v;
    }
    if (L->get_display_dpi) L->get_display_dpi(&out->dpi);
    out->log_w = (int32_t)lroundf((float)out->phys_w / out->vpr);
    out->log_h = (int32_t)lroundf((float)out->phys_h / out->vpr);
    return 0;
}

static const char *auth_status_name(int32_t s) {
    switch (s) {
        case ARK_INJECTION_AUTHORIZED: return "AUTHORIZED";
        case ARK_INJECTION_AUTHORIZING: return "AUTHORIZING";
        case ARK_INJECTION_UNAUTHORIZED: return "UNAUTHORIZED";
        default: return "UNKNOWN";
    }
}

static int query_auth_status(ArkLibs *L, int32_t *out_status) {
    *out_status = -1;
    if (!L->query_auth) return -1;
    int32_t st = -1;
    int32_t rc = L->query_auth(&st);
    if (rc == 0) *out_status = st;
    return rc;
}

static int send_mouse(ArkLibs *L, int32_t action, int32_t button, int32_t x, int32_t y, int32_t axis_type, double axis_val) {
    void *ev = L->create_mouse();
    if (!ev) return -1;
    L->set_mouse_action(ev, action);
    if (L->set_mouse_button) L->set_mouse_button(ev, button);
    if (L->set_mouse_action_time) L->set_mouse_action_time(ev, now_us());
    if (L->set_mouse_display_id) L->set_mouse_display_id(ev, 0);
    if (L->set_mouse_display_x) L->set_mouse_display_x(ev, x);
    if (L->set_mouse_display_y) L->set_mouse_display_y(ev, y);
    if (L->set_mouse_global_x) L->set_mouse_global_x(ev, x);
    if (L->set_mouse_global_y) L->set_mouse_global_y(ev, y);
    if (axis_type >= 0 && L->set_mouse_axis_type && L->set_mouse_axis_value) {
        L->set_mouse_axis_type(ev, axis_type);
        L->set_mouse_axis_value(ev, axis_val);
    }
    int32_t rc = L->inject_mouse_global ? L->inject_mouse_global(ev) : L->inject_mouse(ev);
    L->destroy_mouse(&ev);
    return rc;
}

static int send_key(ArkLibs *L, int32_t action, int32_t keycode) {
    if (!L->create_key || !L->destroy_key || !L->set_key_action || !L->set_key_code || !L->inject_key) {
        return -2;
    }
    void *ev = L->create_key();
    if (!ev) return -1;
    L->set_key_action(ev, action);
    L->set_key_code(ev, keycode);
    if (L->set_key_action_time) L->set_key_action_time(ev, now_us());
    int32_t rc = L->inject_key(ev);
    L->destroy_key(&ev);
    return rc;
}

static int has_flag(int argc, char **argv, const char *flag) {
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], flag) == 0) return 1;
    }
    return 0;
}

static int to_logical(ArkLibs *L, double raw_v, int is_physical) {
    if (!is_physical) return (int32_t)lround(raw_v);
    DisplayInfo di;
    if (get_display_info(L, &di) != 0 || di.vpr <= 0.1f) return (int32_t)lround(raw_v);
    return (int32_t)lround(raw_v / (double)di.vpr);
}

static int lookup_keycode(const char *name) {
    if (!name || !*name) return -1;
    /* Allow numeric keycode directly */
    char *end = NULL;
    long num = strtol(name, &end, 10);
    if (end && *end == '\0' && num >= 0 && num < 10000) {
        return (int)num;
    }
    /* Single char shortcut */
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

static int cmd_info(ArkLibs *L) {
    DisplayInfo di;
    if (get_display_info(L, &di) != 0) return 1;
    int32_t auth_st = -1;
    if (load_input_lib(L) == 0) {
        query_auth_status(L, &auth_st);
    }
    printf("{\"ok\":true,\"displayId\":%llu,\"physicalWidth\":%d,\"physicalHeight\":%d,"
           "\"logicalWidth\":%d,\"logicalHeight\":%d,\"virtualPixelRatio\":%.4f,"
           "\"densityDpi\":%d,\"injectionStatus\":\"%s\",\"injectionCode\":%d}\n",
           (unsigned long long)di.display_id, di.phys_w, di.phys_h,
           di.log_w, di.log_h, di.vpr, di.dpi,
           auth_status_name(auth_st), auth_st);
    return 0;
}

static int cmd_request_auth(ArkLibs *L, int argc, char **argv) {
    int timeout_ms = (argc >= 3) ? atoi(argv[2]) : 15000;
    if (timeout_ms < 500) timeout_ms = 500;
    if (load_input_lib(L) != 0) return 1;

    int32_t st = -1;
    query_auth_status(L, &st);
    if (st == ARK_INJECTION_AUTHORIZED) {
        printf("{\"ok\":true,\"status\":\"AUTHORIZED\",\"code\":%d}\n", st);
        return 0;
    }
    if (!L->request_injection) {
        print_error("OH_Input_RequestInjection unavailable on this OS version", -1);
        return 1;
    }
    g_auth_callback_fired = 0;
    g_auth_callback_status = -1;
    int32_t rc = L->request_injection(on_inject_auth);
    if (rc != 0) {
        print_error("OH_Input_RequestInjection failed", rc);
        return 1;
    }
    int elapsed = 0;
    while (elapsed < timeout_ms) {
        if (g_auth_callback_fired) {
            st = g_auth_callback_status;
            break;
        }
        if (query_auth_status(L, &st) == 0 && st == ARK_INJECTION_AUTHORIZED) {
            break;
        }
        msleep(150);
        elapsed += 150;
    }
    printf("{\"ok\":%s,\"status\":\"%s\",\"code\":%d}\n",
           (st == ARK_INJECTION_AUTHORIZED) ? "true" : "false",
           auth_status_name(st), st);
    return (st == ARK_INJECTION_AUTHORIZED) ? 0 : 1;
}

static int cmd_screenshot(ArkLibs *L, int argc, char **argv) {
    if (argc < 3) {
        print_error("Usage: ark-cua screenshot <output_path> [jpeg|png] [quality]", 0);
        return 1;
    }
    const char *out_path = argv[2];
    const char *fmt = (argc >= 4) ? argv[3] : "jpeg";
    int quality = (argc >= 5) ? atoi(argv[4]) : 85;
    if (quality < 10) quality = 10;
    if (quality > 100) quality = 100;

    int is_png = (strcasecmp(fmt, "png") == 0);
    const char *mime_str = is_png ? "image/png" : "image/jpeg";

    DisplayInfo di;
    if (get_display_info(L, &di) != 0) return 1;
    if (!L->capture_screen) {
        print_error("OH_NativeDisplayManager_CaptureScreenPixelmap unavailable", -1);
        return 1;
    }
    if (load_image_libs(L) != 0) return 1;

    void *pixelmap = NULL;
    int32_t rc = L->capture_screen((uint32_t)di.display_id, &pixelmap);
    if (rc != 0 || !pixelmap) {
        print_error("CaptureScreenPixelmap failed (check CUSTOM_SCREEN_CAPTURE permission)", rc);
        return 1;
    }

    int fd = open(out_path, O_CREAT | O_WRONLY | O_TRUNC, 0600);
    if (fd < 0) {
        L->pixelmap_release(pixelmap);
        print_error(strerror(errno), errno);
        return 1;
    }

    void *packer = NULL;
    void *opts = NULL;
    rc = L->packer_create(&packer);
    if (rc != 0 || !packer) {
        close(fd);
        L->pixelmap_release(pixelmap);
        print_error("OH_ImagePackerNative_Create failed", rc);
        return 1;
    }
    rc = L->pack_opts_create(&opts);
    if (rc != 0 || !opts) {
        L->packer_release(packer);
        close(fd);
        L->pixelmap_release(pixelmap);
        print_error("OH_PackingOptions_Create failed", rc);
        return 1;
    }

    Image_MimeType mime = { (char *)mime_str, strlen(mime_str) };
    L->pack_opts_set_mime(opts, &mime);
    if (L->pack_opts_set_quality && !is_png) {
        L->pack_opts_set_quality(opts, (uint32_t)quality);
    }

    rc = L->packer_pack_to_file(packer, opts, pixelmap, fd);
    L->pack_opts_release(opts);
    L->packer_release(packer);
    L->pixelmap_release(pixelmap);
    close(fd);

    if (rc != 0) {
        print_error("OH_ImagePackerNative_PackToFileFromPixelmap failed", rc);
        return 1;
    }
    struct stat st;
    long long fsize = (stat(out_path, &st) == 0) ? (long long)st.st_size : 0;

    fputs("{\"ok\":true,\"path\":", stdout);
    json_print_escaped(out_path);
    printf(",\"format\":\"%s\",\"physicalWidth\":%d,\"physicalHeight\":%d,"
           "\"logicalWidth\":%d,\"logicalHeight\":%d,\"virtualPixelRatio\":%.4f,\"bytes\":%lld}\n",
           is_png ? "png" : "jpeg",
           di.phys_w, di.phys_h, di.log_w, di.log_h, di.vpr, fsize);
    return 0;
}

static int cmd_move(ArkLibs *L, int argc, char **argv) {
    if (argc < 4) {
        print_error("Usage: ark-cua move <x> <y> [--physical]", 0);
        return 1;
    }
    int is_phys = has_flag(argc, argv, "--physical");
    if (load_input_lib(L) != 0) return 1;
    int32_t x = to_logical(L, atof(argv[2]), is_phys);
    int32_t y = to_logical(L, atof(argv[3]), is_phys);
    int32_t rc = send_mouse(L, ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_NONE, x, y, -1, 0.0);
    if (rc != 0) {
        print_error("Mouse move injection failed", rc);
        return 1;
    }
    printf("{\"ok\":true,\"action\":\"move\",\"x\":%d,\"y\":%d}\n", x, y);
    return 0;
}

static int cmd_click(ArkLibs *L, int argc, char **argv) {
    if (argc < 4) {
        print_error("Usage: ark-cua click <x> <y> [left|right|middle] [count] [--physical]", 0);
        return 1;
    }
    int is_phys = has_flag(argc, argv, "--physical");
    const char *btn_name = (argc >= 5 && argv[4][0] != '-') ? argv[4] : "left";
    int count = (argc >= 6 && argv[5][0] != '-') ? atoi(argv[5]) : 1;
    if (count < 1) count = 1;
    if (count > 5) count = 5;

    int32_t button = ARK_MOUSE_BUTTON_LEFT;
    if (strcasecmp(btn_name, "right") == 0) button = ARK_MOUSE_BUTTON_RIGHT;
    else if (strcasecmp(btn_name, "middle") == 0) button = ARK_MOUSE_BUTTON_MIDDLE;

    if (load_input_lib(L) != 0) return 1;
    int32_t x = to_logical(L, atof(argv[2]), is_phys);
    int32_t y = to_logical(L, atof(argv[3]), is_phys);

    int32_t rc = send_mouse(L, ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_NONE, x, y, -1, 0.0);
    if (rc != 0) {
        print_error("Click pre-move injection failed (check CONTROL_DEVICE / request-auth)", rc);
        return 1;
    }
    msleep(25);
    for (int i = 0; i < count; i++) {
        rc = send_mouse(L, ARK_MOUSE_ACTION_BUTTON_DOWN, button, x, y, -1, 0.0);
        if (rc != 0) {
            print_error("Mouse button down injection failed", rc);
            return 1;
        }
        msleep(35);
        rc = send_mouse(L, ARK_MOUSE_ACTION_BUTTON_UP, button, x, y, -1, 0.0);
        if (rc != 0) {
            print_error("Mouse button up injection failed", rc);
            return 1;
        }
        if (i + 1 < count) msleep(60);
    }
    printf("{\"ok\":true,\"action\":\"click\",\"x\":%d,\"y\":%d,\"button\":\"%s\",\"count\":%d}\n",
           x, y, btn_name, count);
    return 0;
}

static int cmd_drag(ArkLibs *L, int argc, char **argv) {
    if (argc < 6) {
        print_error("Usage: ark-cua drag <x1> <y1> <x2> <y2> [steps] [duration_ms] [--physical]", 0);
        return 1;
    }
    int is_phys = has_flag(argc, argv, "--physical");
    int steps = (argc >= 7 && argv[6][0] != '-') ? atoi(argv[6]) : 12;
    int duration_ms = (argc >= 8 && argv[7][0] != '-') ? atoi(argv[7]) : 240;
    if (steps < 2) steps = 2;
    if (steps > 60) steps = 60;
    if (duration_ms < 20) duration_ms = 20;

    if (load_input_lib(L) != 0) return 1;
    int32_t x1 = to_logical(L, atof(argv[2]), is_phys);
    int32_t y1 = to_logical(L, atof(argv[3]), is_phys);
    int32_t x2 = to_logical(L, atof(argv[4]), is_phys);
    int32_t y2 = to_logical(L, atof(argv[5]), is_phys);

    int32_t rc = send_mouse(L, ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_NONE, x1, y1, -1, 0.0);
    if (rc != 0) { print_error("Drag start move failed", rc); return 1; }
    msleep(20);
    rc = send_mouse(L, ARK_MOUSE_ACTION_BUTTON_DOWN, ARK_MOUSE_BUTTON_LEFT, x1, y1, -1, 0.0);
    if (rc != 0) { print_error("Drag button down failed", rc); return 1; }

    int step_ms = duration_ms / steps;
    if (step_ms < 5) step_ms = 5;
    for (int i = 1; i <= steps; i++) {
        double t = (double)i / (double)steps;
        int32_t cx = (int32_t)lround((double)x1 + (double)(x2 - x1) * t);
        int32_t cy = (int32_t)lround((double)y1 + (double)(y2 - y1) * t);
        msleep(step_ms);
        rc = send_mouse(L, ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_LEFT, cx, cy, -1, 0.0);
        if (rc != 0) {
            send_mouse(L, ARK_MOUSE_ACTION_BUTTON_UP, ARK_MOUSE_BUTTON_LEFT, cx, cy, -1, 0.0);
            print_error("Drag move step failed", rc);
            return 1;
        }
    }
    msleep(20);
    rc = send_mouse(L, ARK_MOUSE_ACTION_BUTTON_UP, ARK_MOUSE_BUTTON_LEFT, x2, y2, -1, 0.0);
    if (rc != 0) { print_error("Drag button up failed", rc); return 1; }

    printf("{\"ok\":true,\"action\":\"drag\",\"x1\":%d,\"y1\":%d,\"x2\":%d,\"y2\":%d,\"steps\":%d}\n",
           x1, y1, x2, y2, steps);
    return 0;
}

static int cmd_scroll(ArkLibs *L, int argc, char **argv) {
    if (argc < 5) {
        print_error("Usage: ark-cua scroll <x> <y> <delta> [vertical|horizontal] [--physical]", 0);
        return 1;
    }
    int is_phys = has_flag(argc, argv, "--physical");
    double delta = atof(argv[4]);
    const char *axis_name = (argc >= 6 && argv[5][0] != '-') ? argv[5] : "vertical";
    int32_t axis = (strcasecmp(axis_name, "horizontal") == 0)
        ? ARK_MOUSE_AXIS_SCROLL_HORIZONTAL
        : ARK_MOUSE_AXIS_SCROLL_VERTICAL;

    if (load_input_lib(L) != 0) return 1;
    int32_t x = to_logical(L, atof(argv[2]), is_phys);
    int32_t y = to_logical(L, atof(argv[3]), is_phys);

    int32_t rc = send_mouse(L, ARK_MOUSE_ACTION_MOVE, ARK_MOUSE_BUTTON_NONE, x, y, -1, 0.0);
    if (rc != 0) { print_error("Scroll pre-move failed", rc); return 1; }
    msleep(15);
    rc = send_mouse(L, ARK_MOUSE_ACTION_AXIS_BEGIN, ARK_MOUSE_BUTTON_NONE, x, y, axis, 0.0);
    if (rc != 0) { print_error("Scroll axis begin failed", rc); return 1; }
    rc = send_mouse(L, ARK_MOUSE_ACTION_AXIS_UPDATE, ARK_MOUSE_BUTTON_NONE, x, y, axis, delta);
    if (rc != 0) {
        send_mouse(L, ARK_MOUSE_ACTION_AXIS_END, ARK_MOUSE_BUTTON_NONE, x, y, axis, 0.0);
        print_error("Scroll axis update failed", rc);
        return 1;
    }
    msleep(15);
    send_mouse(L, ARK_MOUSE_ACTION_AXIS_END, ARK_MOUSE_BUTTON_NONE, x, y, axis, 0.0);

    printf("{\"ok\":true,\"action\":\"scroll\",\"x\":%d,\"y\":%d,\"delta\":%.2f,\"axis\":\"%s\"}\n",
           x, y, delta, (axis == ARK_MOUSE_AXIS_SCROLL_HORIZONTAL) ? "horizontal" : "vertical");
    return 0;
}

static int cmd_key(ArkLibs *L, int argc, char **argv) {
    if (argc < 3) {
        print_error("Usage: ark-cua key <combo>", 0);
        return 1;
    }
    if (load_input_lib(L) != 0) return 1;

    char buf[256];
    strncpy(buf, argv[2], sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';

    int codes[8];
    int ncodes = 0;
    char *tok = strtok(buf, "+");
    while (tok && ncodes < 8) {
        while (*tok == ' ' || *tok == '\t') tok++;
        int kc = lookup_keycode(tok);
        if (kc < 0) {
            print_error("Unknown key name in combo", -1);
            return 1;
        }
        codes[ncodes++] = kc;
        tok = strtok(NULL, "+");
    }
    if (ncodes == 0) {
        print_error("Empty key combo", -1);
        return 1;
    }

    for (int i = 0; i < ncodes; i++) {
        int32_t rc = send_key(L, ARK_KEY_ACTION_DOWN, codes[i]);
        if (rc != 0) {
            for (int j = i - 1; j >= 0; j--) send_key(L, ARK_KEY_ACTION_UP, codes[j]);
            print_error("Key down injection failed", rc);
            return 1;
        }
        msleep(20);
    }
    msleep(25);
    for (int i = ncodes - 1; i >= 0; i--) {
        send_key(L, ARK_KEY_ACTION_UP, codes[i]);
        msleep(15);
    }
    fputs("{\"ok\":true,\"action\":\"key\",\"combo\":", stdout);
    json_print_escaped(argv[2]);
    printf(",\"keys\":%d}\n", ncodes);
    return 0;
}

static int cmd_type(ArkLibs *L, int argc, char **argv) {
    if (argc < 3) {
        print_error("Usage: ark-cua type <text>", 0);
        return 1;
    }
    if (load_input_lib(L) != 0) return 1;

    const char *text = argv[2];
    int typed = 0;
    int skipped = 0;
    for (const unsigned char *p = (const unsigned char *)text; *p; p++) {
        int need_shift = 0;
        int kc = ascii_to_key(*p, &need_shift);
        if (kc < 0) {
            skipped++;
            continue;
        }
        if (need_shift) {
            if (send_key(L, ARK_KEY_ACTION_DOWN, 2047) != 0) {
                print_error("Shift key down failed during type", -1);
                return 1;
            }
            msleep(12);
        }
        int32_t rc = send_key(L, ARK_KEY_ACTION_DOWN, kc);
        if (rc != 0) {
            if (need_shift) send_key(L, ARK_KEY_ACTION_UP, 2047);
            print_error("Key down failed during type", rc);
            return 1;
        }
        msleep(15);
        send_key(L, ARK_KEY_ACTION_UP, kc);
        if (need_shift) {
            msleep(12);
            send_key(L, ARK_KEY_ACTION_UP, 2047);
        }
        msleep(18);
        typed++;
    }
    printf("{\"ok\":true,\"action\":\"type\",\"typed\":%d,\"skipped\":%d}\n", typed, skipped);
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        print_error("Usage: ark-cua <info|request-auth|screenshot|move|click|drag|scroll|key|type> ...", 0);
        return 1;
    }
    ArkLibs libs;
    memset(&libs, 0, sizeof(libs));
    const char *cmd = argv[1];
    int rc = 1;

    if (strcmp(cmd, "info") == 0) rc = cmd_info(&libs);
    else if (strcmp(cmd, "request-auth") == 0) rc = cmd_request_auth(&libs, argc, argv);
    else if (strcmp(cmd, "screenshot") == 0) rc = cmd_screenshot(&libs, argc, argv);
    else if (strcmp(cmd, "move") == 0) rc = cmd_move(&libs, argc, argv);
    else if (strcmp(cmd, "click") == 0) rc = cmd_click(&libs, argc, argv);
    else if (strcmp(cmd, "drag") == 0) rc = cmd_drag(&libs, argc, argv);
    else if (strcmp(cmd, "scroll") == 0) rc = cmd_scroll(&libs, argc, argv);
    else if (strcmp(cmd, "key") == 0) rc = cmd_key(&libs, argc, argv);
    else if (strcmp(cmd, "type") == 0) rc = cmd_type(&libs, argc, argv);
    else {
        print_error("Unknown subcommand", -1);
        rc = 1;
    }
    fflush(stdout);
    fflush(stderr);
    _exit(rc);
}
