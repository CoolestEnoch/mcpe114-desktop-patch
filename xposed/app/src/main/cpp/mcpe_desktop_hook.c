// Legacy Xposed self-contained native hook adapter for MCPE 1.1.4.51 (and optional Toolbox 4.3).
// Freestanding ARMv7 C: compiles identically via Android NDK CMake or
// standalone clang against libandroid.so / liblog.so / libdl.so / libc.so stubs.
#include <jni.h>
#include <stdbool.h>
#include <stdint.h>

#define EXPORT __attribute__((visibility("default"), used))

typedef struct Event Event;
typedef struct App App;
typedef int (*Input)(App *, Event *);

// Public prefixes of ANativeActivity and android_app (android_native_app_glue).
typedef struct {
    void *callbacks;
    JavaVM *vm;
    JNIEnv *env;
    jobject clazz;
    const char *internalDataPath, *externalDataPath;
    int sdkVersion;
} Activity;

struct App {
    void *userData;
    void (*onAppCmd)(App *, int);
    Input onInputEvent;
    Activity *activity;
};

struct dl_phdr_info {
    uintptr_t dlpi_addr;
    const char *dlpi_name;
    const void *dlpi_phdr;
    uint16_t dlpi_phnum;
};

extern int dl_iterate_phdr(int (*callback)(struct dl_phdr_info *, unsigned long, void *), void *data);
extern int mprotect(void *addr, unsigned long len, int prot);
extern int AInputEvent_getType(Event *);
extern int AInputEvent_getSource(Event *);
extern int AKeyEvent_getKeyCode(Event *);
extern int AKeyEvent_getAction(Event *);
extern int AKeyEvent_getMetaState(Event *);
extern int AKeyEvent_getRepeatCount(Event *);
extern int AMotionEvent_getAction(Event *);
extern int AMotionEvent_getButtonState(Event *);
extern int AMotionEvent_getEdgeFlags(Event *);
extern float AMotionEvent_getAxisValue(Event *, int, unsigned);
extern float AMotionEvent_getX(Event *, unsigned);
extern float AMotionEvent_getY(Event *, unsigned);
extern unsigned long AMotionEvent_getHistorySize(Event *);
extern float AMotionEvent_getHistoricalX(Event *, unsigned, unsigned long);
extern float AMotionEvent_getHistoricalY(Event *, unsigned, unsigned long);
extern float AMotionEvent_getHistoricalAxisValue(Event *, int, unsigned, unsigned long);
extern int __android_log_print(int, const char *, const char *, ...);

#define LOG(...) __android_log_print(4, "MCDesktopHook", __VA_ARGS__)
#define LOGW(...) __android_log_print(5, "MCDesktopHook", __VA_ARGS__)

#define ELF_MAGIC 0x464c457fU

typedef struct { signed char container; int index; } Slot;
typedef struct { int state; unsigned char key; unsigned char pad[3]; } KeyAction;
typedef struct { KeyAction *start, *finish, *end; } KeyVec;

static volatile int g_mc_hooked = 0;

// JNI bridge to com.mc114.fix.NativeBridge
static JavaVM *g_vm = 0;
static jclass g_bridge_cls = 0;
static jmethodID g_mid_capture = 0;
static jmethodID g_mid_multiline = 0;

// Resolved MCPE / Toolbox symbols
static void (*p_mouse)(unsigned char, unsigned char, short, short, short, short) = 0;
static void (*p_relative)(unsigned char, unsigned char, short, short) = 0;
static bool (*p_grabbed)(void *) = 0;
static bool (*p_touchMode)(void *) = 0;
static void *(*p_localPlayer)(void *) = 0;
static void *(*p_supplies)(void *) = 0;
static Slot (*p_selected)(void *) = 0;
static void (*p_selectSlot)(void *, int, signed char) = 0;
static void (*p_resetTextBoxInhibit)(void *) = 0;
static void *(*p_appPlatform)(void) = 0;
static void (*p_direction)(void *, int, float, float, int, int) = 0;
static KeyVec *p_keyInputs = 0;
static int *p_keyStates = 0;
static void (*p_keyPushSlow)(KeyVec *, KeyAction *) = 0;
static void (*p_openToolbox)(void) = 0;

// Original hooked function pointers
static void (*orig_command)(App *, int) = 0;
static void (*orig_update)(void *) = 0;
static int (*orig_keyMode)(void *) = 0;
static bool (*orig_mouseTick)(void *, void *) = 0;
static void (*orig_showKb)(void *, const void *, int, bool, bool, bool, const void *) = 0;
static void (*orig_hideKb)(void *) = 0;
static Input orig_input = 0;

// Runtime input state
static bool g_focus, g_play, g_desktop, g_requested, g_lastAbsolute, g_keyAfterCapture;
static bool g_textEditing, g_textMultiLine, g_synthShift;
static int g_buttons, g_wheelSteps;
static bool g_toolboxPending, g_toolboxKeyDown;
static float g_menuWheel;
static float g_prevX, g_prevY, g_fractionX, g_fractionY;

static bool call_bridge_bool(jmethodID mid, bool value) {
    if (!g_vm || !g_bridge_cls || !mid) return false;
    JNIEnv *env = 0;
    bool attached = false;
    if ((*g_vm)->GetEnv(g_vm, (void **)&env, JNI_VERSION_1_6) == JNI_EDETACHED) {
        if ((*g_vm)->AttachCurrentThread(g_vm, (void **)&env, 0) != JNI_OK) return false;
        attached = true;
    }
    bool ok = false;
    if ((*env)->PushLocalFrame(env, 8) == 0) {
        (*env)->CallStaticVoidMethod(env, g_bridge_cls, mid, (jboolean)(value ? JNI_TRUE : JNI_FALSE));
        ok = true;
        (*env)->PopLocalFrame(env, 0);
    }
    if ((*env)->ExceptionCheck(env)) {
        (*env)->ExceptionDescribe(env);
        (*env)->ExceptionClear(env);
        ok = false;
    }
    if (attached) (*g_vm)->DetachCurrentThread(g_vm);
    return ok;
}

static void onShowKeyboard(void *self, const void *text, int maxLen, bool limit, bool numbers, bool multiLine, const void *pos) {
    g_textEditing = true;
    g_textMultiLine = multiLine;
    LOG("showKb multi=%d max=%d", multiLine, maxLen);
    call_bridge_bool(g_mid_multiline, multiLine);
    orig_showKb(self, text, maxLen, limit, numbers, multiLine, pos);
}

static void onHideKeyboard(void *self) {
    g_textEditing = false;
    g_textMultiLine = false;
    LOG("hideKb");
    call_bridge_bool(g_mid_multiline, false);
    orig_hideKb(self);
}

static void feedKey(unsigned char key, int state) {
    if (!p_keyInputs || !p_keyStates) return;
    if (p_keyInputs->finish != p_keyInputs->end) {
        KeyAction *slot = p_keyInputs->finish;
        slot->state = state;
        slot->key = key;
        slot->pad[0] = slot->pad[1] = slot->pad[2] = 0;
        p_keyInputs->finish = slot + 1;
    } else if (p_keyPushSlow) {
        KeyAction act;
        act.state = state;
        act.key = key;
        act.pad[0] = act.pad[1] = act.pad[2] = 0;
        p_keyPushSlow(p_keyInputs, &act);
    }
    p_keyStates[key] = state;
}

static void capture(bool enable) {
    if (g_requested == enable) return;
    g_requested = enable;
    g_lastAbsolute = false;
    g_fractionX = g_fractionY = 0;
    if (enable) g_keyAfterCapture = false;
    if (call_bridge_bool(g_mid_capture, enable)) {
        LOG("capture=%d", enable);
    } else {
        LOGW("capture=%d (bridge not yet registered)", enable);
    }
}

static void buttonState(int next) {
    if (!p_relative) return;
    for (int n = 0; n < 3; n++) {
        int mask = 1 << n;
        if ((next ^ g_buttons) & mask) p_relative(n + 1, !!(next & mask), 0, 0);
    }
    g_buttons = next;
}

static void syncCapture(void) {
    bool wanted = g_desktop && g_play && g_focus;
    if (wanted != g_requested) {
        buttonState(0);
        g_wheelSteps = 0;
        g_menuWheel = 0;
        capture(wanted);
    }
}

static int keyboardMode(void *self) {
    return g_desktop ? 1 : orig_keyMode(self);
}

static bool tickMouse(void *mapper, void *queue) {
    bool active = orig_mouseTick(mapper, queue);
    if (!g_menuWheel || !p_direction) return active;
    p_direction(queue, 2, 0, g_menuWheel, 2, -1);
    g_menuWheel = 0;
    return true;
}

static void frame(void *game) {
    if (g_toolboxPending) {
        g_toolboxPending = false;
        if (p_openToolbox && p_grabbed && p_grabbed(game) && p_localPlayer && p_localPlayer(game)) {
            buttonState(0);
            p_openToolbox();
        }
    }
    if (g_wheelSteps && p_grabbed && p_grabbed(game) && p_localPlayer && p_supplies && p_selected && p_selectSlot) {
        void *player = p_localPlayer(game);
        void *inv = player ? p_supplies(player) : 0;
        if (inv) {
            Slot s = p_selected(inv);
            int index = (s.index + 9 + g_wheelSteps % 9) % 9;
            if (s.index >= 0 && s.index < 9) p_selectSlot(inv, index, s.container);
        }
    }
    g_wheelSteps = 0;
    orig_update(game);
    bool now = p_grabbed ? p_grabbed(game) : false;
    static int last = -1;
    int state = now | ((p_touchMode ? p_touchMode(game) : 0) << 1);
    if (last != state) {
        LOG("grab=%d touch=%d", now, state >> 1);
        last = state;
    }
    bool wasPlay = g_play;
    g_play = now;
    if (g_play && p_resetTextBoxInhibit) p_resetTextBoxInhibit(game);
    if (g_play && !wasPlay && p_appPlatform && orig_hideKb) {
        void *plat = p_appPlatform();
        if (plat) onHideKeyboard(plat);
    }
    syncCapture();
}

static void move(float dx, float dy) {
    if (!p_relative) return;
    g_fractionX += dx;
    g_fractionY += dy;
    int x = (int)g_fractionX, y = (int)g_fractionY;
    g_fractionX -= x;
    g_fractionY -= y;
    if (x || y) p_relative(0, 0, x, y);
}

enum {
    KEY = 1, MOTION = 2, MOUSE = 0x2002, RELATIVE = 0x20004, TOUCH = 0x1002,
    DOWN = 0, UP = 1, MOVE = 2, CANCEL = 3, HOVER = 7, SCROLL = 8,
    KEYCODE_DPAD_UP = 19, KEYCODE_DPAD_DOWN = 20, KEYCODE_DPAD_LEFT = 21, KEYCODE_DPAD_RIGHT = 22,
    KEYCODE_B = 30, KEYCODE_TAB = 61
};

static int handle(App *a, Event *event) {
    g_focus = true;
    int source = AInputEvent_getSource(event);
    int type = AInputEvent_getType(event);
    if (type == KEY) {
        int key = AKeyEvent_getKeyCode(event);
        int action = AKeyEvent_getAction(event);
        if (action == DOWN && !g_keyAfterCapture) {
            g_keyAfterCapture = true;
            LOG("key=%d play=%d", key, g_play);
        }
        if (key == KEYCODE_B && p_openToolbox) {
            if (g_play && action == DOWN && !AKeyEvent_getRepeatCount(event)) {
                g_toolboxKeyDown = true;
                g_toolboxPending = true;
            }
            if (g_toolboxKeyDown) {
                if (action == UP) g_toolboxKeyDown = false;
                return 1;
            }
        }
        if (!g_play) {
            if (key == KEYCODE_TAB) {
                if (action == DOWN) {
                    if ((AKeyEvent_getMetaState(event) & 1) && p_keyStates && !p_keyStates[0x10]) {
                        p_keyStates[0x10] = 1;
                        g_synthShift = true;
                    }
                    feedKey(0x09, 1);
                } else if (action == UP) {
                    feedKey(0x09, 0);
                    if (g_synthShift && p_keyStates) {
                        p_keyStates[0x10] = 0;
                        g_synthShift = false;
                    }
                }
                return 1;
            }
            if (g_textEditing) {
                if (!g_textMultiLine && (key == KEYCODE_DPAD_UP || key == KEYCODE_DPAD_DOWN)) {
                    if (action == DOWN || action == UP)
                        feedKey(key == KEYCODE_DPAD_UP ? 0x26 : 0x28, action == DOWN ? 1 : 0);
                    return 1;
                }
                if (key == KEYCODE_DPAD_LEFT || key == KEYCODE_DPAD_RIGHT ||
                    (g_textMultiLine && (key == KEYCODE_DPAD_UP || key == KEYCODE_DPAD_DOWN))) {
                    return 0;
                }
            }
        }
        if (action == DOWN &&
            (key == 51 || key == 29 || key == 47 || key == 32 || key == 62)) {
            g_desktop = true;
            syncCapture();
        }
        return orig_input(a, event);
    }
    if (type != MOTION) return orig_input(a, event);
    int action = AMotionEvent_getAction(event) & 255;
    bool rel = (source & RELATIVE) == RELATIVE;
    if (!rel && (source & MOUSE) != MOUSE) {
        if ((source & TOUCH) == TOUCH && action == DOWN) {
            g_desktop = false;
            buttonState(0);
            syncCapture();
        }
        return orig_input(a, event);
    }
    g_desktop = true;
    syncCapture();
    float x = AMotionEvent_getX(event, 0), y = AMotionEvent_getY(event, 0);
    int next = AMotionEvent_getButtonState(event) & 7;
    if (action == CANCEL) {
        buttonState(0);
        g_lastAbsolute = false;
        return 1;
    }
    if (rel) {
        if ((g_requested || g_play) && (action == MOVE || action == HOVER)) {
            float dx = x, dy = y;
            unsigned long hist = AMotionEvent_getHistorySize(event);
            for (unsigned long i = 0; i < hist; i++) {
                dx += AMotionEvent_getHistoricalX(event, 0, i);
                dy += AMotionEvent_getHistoricalY(event, 0, i);
            }
            move(dx, dy);
        }
    } else if (g_requested) {
        if (action == MOVE || action == HOVER) {
            float dx = AMotionEvent_getAxisValue(event, 27, 0);
            float dy = AMotionEvent_getAxisValue(event, 28, 0);
            unsigned long hist = AMotionEvent_getHistorySize(event);
            for (unsigned long i = 0; i < hist; i++) {
                dx += AMotionEvent_getHistoricalAxisValue(event, 27, 0, i);
                dy += AMotionEvent_getHistoricalAxisValue(event, 28, 0, i);
            }
            if (dx || dy) move(dx, dy);
            else if (g_lastAbsolute) move(x - g_prevX, y - g_prevY);
            g_prevX = x; g_prevY = y; g_lastAbsolute = true;
        }
    } else if (p_mouse) {
        p_mouse(0, 0, (short)x, (short)y, 0, 0);
    }
    if (action == DOWN && !next) next = 1;
    if (action == UP) next = 0;
    buttonState(next);
    if (action == SCROLL) {
        float wheel = AMotionEvent_getAxisValue(event, 9, 0);
        if (wheel && g_requested) g_wheelSteps += wheel > 0 ? -1 : 1;
        else if (wheel) g_menuWheel += wheel;
    }
    return 1;
}

static void appCommand(App *a, int cmd) {
    orig_command(a, cmd);
    if (a->onInputEvent && a->onInputEvent != handle) {
        LOG("Input ready Android %d", a->activity ? a->activity->sdkVersion : -1);
        orig_input = a->onInputEvent;
        a->onInputEvent = handle;
    }
    if (cmd == 6 || cmd == 11) g_focus = true;
    if (cmd == 7 || cmd == 13 || cmd == 15) {
        g_focus = false;
        g_toolboxPending = g_toolboxKeyDown = false;
        if (g_synthShift && p_keyStates) {
            p_keyStates[0x10] = 0;
            g_synthShift = false;
        }
        g_menuWheel = 0;
        buttonState(0);
    }
    syncCapture();
    if (cmd == 15) {
        a->onInputEvent = orig_input;
    }
}

static void patch_slot(uintptr_t addr, void *replacement) {
    uintptr_t page = addr & ~4095UL;
    if (mprotect((void *)page, 4096, 3 /* PROT_READ | PROT_WRITE */) == 0) {
        *(void **)addr = replacement;
    } else {
        LOGW("mprotect failed at %p", (void *)addr);
    }
}

struct find_mod_ctx {
    const char *suffix;
    uintptr_t base;
};

static bool ends_with(const char *s, const char *suffix) {
    if (!s || !suffix) return false;
    unsigned long slen = 0, sufflen = 0;
    while (s[slen]) slen++;
    while (suffix[sufflen]) sufflen++;
    if (sufflen > slen) return false;
    for (unsigned long i = 0; i < sufflen; i++) {
        if (s[slen - sufflen + i] != suffix[i]) return false;
    }
    return true;
}

static int find_mod_cb(struct dl_phdr_info *info, unsigned long size, void *data) {
    (void)size;
    struct find_mod_ctx *ctx = (struct find_mod_ctx *)data;
    if (info && info->dlpi_name && info->dlpi_addr && ends_with(info->dlpi_name, ctx->suffix)) {
        ctx->base = info->dlpi_addr;
        return 1;
    }
    return 0;
}

static uintptr_t find_module_base(const char *suffix) {
    struct find_mod_ctx ctx;
    ctx.suffix = suffix;
    ctx.base = 0;
    dl_iterate_phdr(find_mod_cb, &ctx);
    return ctx.base;
}

static void try_resolve_toolbox(void) {
    if (p_openToolbox) return;
    uintptr_t tb_base = find_module_base("libtbmenu.so");
    if (tb_base && *(const uint32_t *)tb_base == ELF_MAGIC) {
        p_openToolbox = (void (*)(void))(tb_base + 0x00010b71);
        LOG("Toolbox B hotkey enabled (base=%p)", (void *)tb_base);
    }
}

EXPORT jint JNI_OnLoad(JavaVM *vm, void *reserved) {
    (void)reserved;
    g_vm = vm;
    return JNI_VERSION_1_6;
}

EXPORT void Java_com_mc114_fix_NativeBridge_nativeRegisterBridge(JNIEnv *env, jclass cls) {
    if (!env || !cls) return;
    (*env)->GetJavaVM(env, &g_vm);
    if (g_bridge_cls) {
        (*env)->DeleteGlobalRef(env, g_bridge_cls);
    }
    g_bridge_cls = (jclass)(*env)->NewGlobalRef(env, cls);
    g_mid_capture = (*env)->GetStaticMethodID(env, cls, "onCaptureRequest", "(Z)V");
    g_mid_multiline = (*env)->GetStaticMethodID(env, cls, "onMultiLineChanged", "(Z)V");
    LOG("NativeBridge registered (capture=%p multiLine=%p)", g_mid_capture, g_mid_multiline);
}

EXPORT jboolean Java_com_mc114_fix_NativeBridge_nativeTryHook(JNIEnv *env, jclass cls) {
    (void)env;
    (void)cls;
    try_resolve_toolbox();
    if (g_mc_hooked) return JNI_TRUE;

    uintptr_t base = find_module_base("libminecraftpe.so");
    if (!base) return JNI_FALSE;

    if (*(const uint32_t *)base != ELF_MAGIC ||
        (*(void **)(base + 0x024048b4) != (void *)(base + 0x00b5e37d) &&
         *(const uint32_t *)(base + 0x00b5e37c) != 0xb082b570U)) {
        LOGW("Unsupported libminecraftpe.so version (base=%p)", (void *)base);
        return JNI_FALSE;
    }
    if (__sync_lock_test_and_set(&g_mc_hooked, 1)) return JNI_TRUE;

    p_mouse               = (void (*)(unsigned char, unsigned char, short, short, short, short))(base + 0x012e12c1);
    p_relative            = (void (*)(unsigned char, unsigned char, short, short))(base + 0x012e12f1);
    p_grabbed             = (bool (*)(void *))(base + 0x00b87305);
    p_touchMode           = (bool (*)(void *))(base + 0x00b8737d);
    p_localPlayer         = (void *(*)(void *))(base + 0x00b84265);
    p_supplies            = (void *(*)(void *))(base + 0x015c49bd);
    p_selected            = (Slot (*)(void *))(base + 0x015ce3c1);
    p_selectSlot          = (void (*)(void *, int, signed char))(base + 0x015cd3bd);
    p_resetTextBoxInhibit = (void (*)(void *))(base + 0x00b871df);
    p_appPlatform         = (void *(*)(void))(base + 0x013dc261);
    p_direction           = (void (*)(void *, int, float, float, int, int))(base + 0x012ddebb);
    p_keyInputs           = (KeyVec *)(base + 0x0245e030);
    p_keyStates           = (int *)(base + 0x0245e054);
    p_keyPushSlow         = (void (*)(KeyVec *, KeyAction *))(base + 0x00b57695);

    orig_command   = (void (*)(App *, int))(base + 0x00b5e37d);
    orig_update    = (void (*)(void *))(base + 0x00b83a49);
    orig_keyMode   = (int (*)(void *))(base + 0x012e0999);
    orig_mouseTick = (bool (*)(void *, void *))(base + 0x012e1575);
    orig_showKb    = (void (*)(void *, const void *, int, bool, bool, bool, const void *))(base + 0x00b4b3e5);
    orig_hideKb    = (void (*)(void *))(base + 0x00b4b52d);

    patch_slot(base + 0x024048b4, (void *)appCommand);
    patch_slot(base + 0x023670ac, (void *)frame);
    patch_slot(base + 0x02405a80, (void *)frame);
    patch_slot(base + 0x02376930, (void *)keyboardMode);
    patch_slot(base + 0x02414e68, (void *)keyboardMode);
    patch_slot(base + 0x0237695c, (void *)tickMouse);
    patch_slot(base + 0x02414e94, (void *)tickMouse);
    patch_slot(base + 0x023668a0, (void *)onShowKeyboard);
    patch_slot(base + 0x02366ad8, (void *)onShowKeyboard);
    patch_slot(base + 0x02404214, (void *)onShowKeyboard);
    patch_slot(base + 0x023668a4, (void *)onHideKeyboard);
    patch_slot(base + 0x02366adc, (void *)onHideKeyboard);
    patch_slot(base + 0x02404218, (void *)onHideKeyboard);

    LOG("Self-contained desktop hooks installed (base=%p)", (void *)base);
    return JNI_TRUE;
}

EXPORT jboolean Java_com_mc114_fix_NativeBridge_nativeIsCaptureRequested(JNIEnv *env, jclass cls) {
    (void)env;
    (void)cls;
    return (jboolean)(g_requested ? JNI_TRUE : JNI_FALSE);
}

EXPORT jboolean Java_com_mc114_fix_NativeBridge_nativeIsMultiLine(JNIEnv *env, jclass cls) {
    (void)env;
    (void)cls;
    return (jboolean)(g_textMultiLine ? JNI_TRUE : JNI_FALSE);
}
