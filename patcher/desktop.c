// ARMv7 input adapter for the Toolbox 4.3 TML loader and MCPE 1.1.4.51.
// Input and gameplay state are handled together on NativeActivity's game thread.
#include <jni.h>
#include <stdbool.h>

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
#define LOG(...) __android_log_print(4, "MCDesktop", __VA_ARGS__)

#ifndef STANDALONE_MC
extern void registerHook(const char *, void *, void **) __asm__("_ZN3tml17StaticHookManager12registerHookEPKcPvPS3_");
extern void openToolbox(void) __asm__("_ZN14FloatingButton5clickEv");
#else
#include <stdint.h>
typedef struct {
    const char *dli_fname;
    void *dli_fbase;
    const char *dli_sname;
    void *dli_saddr;
} Dl_info;
extern int dladdr(const void *, Dl_info *);
extern int mprotect(void *, unsigned long, int);
extern void android_app_pre_exec_cmd(App *, int);
#endif
extern void mouse(unsigned char, unsigned char, short, short, short, short) __asm__("_ZN5Mouse4feedEccssss");
extern void relative(unsigned char, unsigned char, short, short) __asm__("_ZN5Mouse12feedRelativeEccss");
extern bool grabbed(void *) __asm__("_ZNK13MinecraftGame15getMouseGrabbedEv");
extern bool touchMode(void *) __asm__("_ZN13MinecraftGame14useTouchscreenEv");
extern void *localPlayer(void *) __asm__("_ZN13MinecraftGame21getPrimaryLocalPlayerEv");
extern void *supplies(void *) __asm__("_ZNK6Player11getSuppliesEv");
typedef struct { signed char container; int index; } Slot;
extern Slot selected(void *) __asm__("_ZNK20PlayerInventoryProxy15getSelectedSlotEv");
extern void selectSlot(void *, int, signed char) __asm__("_ZN20PlayerInventoryProxy10selectSlotEi11ContainerID");
extern void resetTextBoxInhibit(void *) __asm__("_ZN13MinecraftGame33resetInhibitInputDueToTextBoxModeEv");
extern void *appPlatform(void) __asm__("_ZN11AppPlatform9singletonEv");
extern void direction(void *, int, float, float, int, int) __asm__("_ZN15InputEventQueue16enqueueDirectionE11DirectionIdff11FocusImpacti");

typedef struct { int state; unsigned char key; unsigned char pad[3]; } KeyAction;
typedef struct { KeyAction *start, *finish, *end; } KeyVec;
extern KeyVec keyInputs __asm__("_ZN8Keyboard7_inputsE");
extern int keyStates[256] __asm__("_ZN8Keyboard7_statesE");
extern void keyPushSlow(KeyVec *, KeyAction *) __asm__("_ZNSt6vectorI14KeyboardActionSaIS0_EE19_M_emplace_back_auxIJS0_EEEvDpOT_");

static void (*command)(App *, int);
static void (*update)(void *);
static int (*keyMode)(void *);
static bool (*mouseTick)(void *, void *);
static void (*showKb)(void *, const void *, int, bool, bool, bool, const void *);
static void (*hideKb)(void *);
static Input input;
static App *app;
static bool focus, play, desktop, requested, lastAbsolute, keyAfterCapture;
static bool textEditing, textMultiLine, synthShift;
static int buttons, wheelSteps;
static bool toolboxPending;
#ifndef STANDALONE_MC
static bool toolboxKeyDown;
#endif
static float menuWheel;
static float prevX, prevY, fractionX, fractionY;

static bool callActivityBool(const char *name, bool value) {
    if (!app || !app->activity) return false;
    Activity *a = app->activity;
    JavaVM *vm = a->vm;
    JNIEnv *env;
    bool ok = false;
    bool attach = (*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) == JNI_EDETACHED;
    if (attach && (*vm)->AttachCurrentThread(vm, (void **)&env, 0) != JNI_OK) return false;
    if ((*env)->PushLocalFrame(env, 12) == 0) {
        jclass cls = (*env)->GetObjectClass(env, a->clazz);
        jmethodID method = (*env)->GetMethodID(env, cls, name, "(Z)V");
        if (method) {
            (*env)->CallVoidMethod(env, a->clazz, method, value);
            ok = true;
        }
        (*env)->PopLocalFrame(env, 0);
    }
    if ((*env)->ExceptionCheck(env)) {
        (*env)->ExceptionDescribe(env);
        (*env)->ExceptionClear(env);
        ok = false;
    }
    if (attach) (*vm)->DetachCurrentThread(vm);
    return ok;
}

static void onShowKeyboard(void *self, const void *text, int maxLen, bool limit, bool numbers, bool multiLine, const void *pos) {
    textEditing = true;
    textMultiLine = multiLine;
    LOG("showKb multi=%d max=%d", multiLine, maxLen);
    callActivityBool("setKeyboardMultiLine", multiLine);
    showKb(self, text, maxLen, limit, numbers, multiLine, pos);
}

static void onHideKeyboard(void *self) {
    textEditing = false;
    textMultiLine = false;
    LOG("hideKb");
    callActivityBool("setKeyboardMultiLine", false);
    hideKb(self);
}

static void feedKey(unsigned char key, int state) {
    if (keyInputs.finish != keyInputs.end) {
        KeyAction *slot = keyInputs.finish;
        slot->state = state;
        slot->key = key;
        slot->pad[0] = slot->pad[1] = slot->pad[2] = 0;
        keyInputs.finish = slot + 1;
    } else {
        KeyAction act;
        act.state = state;
        act.key = key;
        act.pad[0] = act.pad[1] = act.pad[2] = 0;
        keyPushSlow(&keyInputs, &act);
    }
    keyStates[key] = state;
}

// The activity is a global reference supplied by NativeActivity.
static void capture(bool enable) {
    if (!app || requested == enable) return;
    requested = enable;
    lastAbsolute = false;
    fractionX = fractionY = 0;
    if (enable) keyAfterCapture = false;
    Activity *a = app->activity;
    if (!a || a->sdkVersion < 24) return;
    // Throwback32 reports 24 in ANativeActivity even on Android 12+.
    // Let the activity check the platform API and post to its UI thread.
    if (callActivityBool("desktopCapture", enable))
        LOG("capture=%d sdk=%d", enable, a->sdkVersion);
    else
        LOG("Pointer capture unavailable");
}

static void buttonState(int next) {
    for (int n = 0; n < 3; n++) {
        int mask = 1 << n;
        if ((next ^ buttons) & mask) relative(n + 1, !!(next & mask), 0, 0);
    }
    buttons = next;
}

static void syncCapture(void) {
    bool wanted = desktop && play && focus;
    if (wanted != requested) {
        buttonState(0);
        wheelSteps = 0;
        menuWheel = 0;
        capture(wanted);
    }
}

static int keyboardMode(void *self) {
    // The stock keyboard mapper reports 0 (no mode change). Use mouse mode 1.
    return desktop ? 1 : keyMode(self);
}

// The game's ARM build reads wheel values as unsigned chars. Deliver a signed
// wheel direction after MouseMapper has updated the pointer for hit testing.
static bool tickMouse(void *mapper, void *queue) {
    bool active = mouseTick(mapper, queue);
    if (!menuWheel) return active;
    direction(queue, 2, 0, menuWheel, 2, -1);
    menuWheel = 0;
    return true;
}

static void frame(void *game) {
    if (toolboxPending) {
        toolboxPending = false;
#ifndef STANDALONE_MC
        if (grabbed(game) && localPlayer(game)) {
            buttonState(0);
            openToolbox();
        }
#endif
    }
    // This Android build's MouseMapper loses the sign of a wheel event.
    // Select through the same inventory interface as the game's hotbar.
    if (wheelSteps && grabbed(game)) {
        void *player = localPlayer(game);
        void *inv = player ? supplies(player) : 0;
        if (inv) {
            Slot s = selected(inv);
            int index = (s.index + 9 + wheelSteps % 9) % 9;
            if (s.index >= 0 && s.index < 9) selectSlot(inv, index, s.container);
        }
    }
    wheelSteps = 0;
    update(game);
    bool now = grabbed(game);
    static int last = -1;
    int state = now | (touchMode(game) << 1);
    if (last != state) {
        LOG("grab=%d touch=%d", now, state >> 1);
        last = state;
    }
    bool wasPlay = play;
    play = now;
    if (play) resetTextBoxInhibit(game);
    if (play && !wasPlay) {
        void *plat = appPlatform();
        if (plat && hideKb) onHideKeyboard(plat);
    }
    syncCapture();
}

static void move(float dx, float dy) {
    // Feed raw 1:1 relative counts; the game applies the Keyboard & Mouse
    // sensitivity slider after this step.
    fractionX += dx;
    fractionY += dy;
    int x = (int)fractionX, y = (int)fractionY;
    fractionX -= x;
    fractionY -= y;
    if (x || y) relative(0, 0, x, y);
}

enum { KEY = 1, MOTION = 2, MOUSE = 0x2002, RELATIVE = 0x20004, TOUCH = 0x1002,
       DOWN = 0, UP = 1, MOVE = 2, CANCEL = 3, HOVER = 7, SCROLL = 8,
       KEYCODE_DPAD_UP = 19, KEYCODE_DPAD_DOWN = 20, KEYCODE_DPAD_LEFT = 21, KEYCODE_DPAD_RIGHT = 22,
       KEYCODE_B = 30, KEYCODE_TAB = 61 };

static int handle(App *a, Event *event) {
    focus = true;  // An input event also confirms window focus on older glue versions.
    int source = AInputEvent_getSource(event);
    int type = AInputEvent_getType(event);
    if (type == KEY) {
        int key = AKeyEvent_getKeyCode(event);
        int action = AKeyEvent_getAction(event);
        if (action == DOWN && !keyAfterCapture) {
            keyAfterCapture = true;
            LOG("key=%d play=%d", key, play);
        }
#ifndef STANDALONE_MC
        if (key == KEYCODE_B) {
            // Only claim a press that starts in gameplay. Keep text input
            // intact, and swallow repeats and the matching release in the menu.
            if (play && action == DOWN && !AKeyEvent_getRepeatCount(event)) {
                toolboxKeyDown = true;
                toolboxPending = true;
            }
            if (toolboxKeyDown) {
                if (action == UP) toolboxKeyDown = false;
                return 1;
            }
        }
#endif
        if (!play) {
            if (action == DOWN &&
                (key == KEYCODE_TAB || key == KEYCODE_DPAD_UP || key == KEYCODE_DPAD_DOWN ||
                 key == KEYCODE_DPAD_LEFT || key == KEYCODE_DPAD_RIGHT || key == 67 || key == 112)) {
                LOG("uiKey=%d edit=%d multi=%d", key, textEditing, textMultiLine);
            }
            if (key == KEYCODE_TAB) {
                if (action == DOWN) {
                    if ((AKeyEvent_getMetaState(event) & 1) && !keyStates[0x10]) {
                        keyStates[0x10] = 1;
                        synthShift = true;
                    }
                    feedKey(0x09, 1);
                } else if (action == UP) {
                    feedKey(0x09, 0);
                    if (synthShift) {
                        keyStates[0x10] = 0;
                        synthShift = false;
                    }
                }
                return 1;
            }
            if (textEditing) {
                if (!textMultiLine && (key == KEYCODE_DPAD_UP || key == KEYCODE_DPAD_DOWN)) {
                    if (action == DOWN || action == UP)
                        feedKey(key == KEYCODE_DPAD_UP ? 0x26 : 0x28, action == DOWN ? 1 : 0);
                    return 1;
                }
                if (key == KEYCODE_DPAD_LEFT || key == KEYCODE_DPAD_RIGHT ||
                    (textMultiLine && (key == KEYCODE_DPAD_UP || key == KEYCODE_DPAD_DOWN))) {
                    return 0;
                }
            }
        }
        if (action == DOWN &&
            (key == 51 || key == 29 || key == 47 || key == 32 || key == 62)) {
            desktop = true;
            syncCapture();
        }
        return input(a, event);
    }
    if (type != MOTION) return input(a, event);
    int action = AMotionEvent_getAction(event) & 255;
    bool rel = (source & RELATIVE) == RELATIVE;
    if (!rel && (source & MOUSE) != MOUSE) {
        if ((source & TOUCH) == TOUCH && action == DOWN) {
            desktop = false;
            buttonState(0);
            syncCapture();
        }
        return input(a, event);
    }
    desktop = true;
    syncCapture();
    float x = AMotionEvent_getX(event,0), y = AMotionEvent_getY(event,0);
    int next = AMotionEvent_getButtonState(event) & 7;
    if (action == CANCEL) {
        buttonState(0);
        lastAbsolute = false;
        return 1;
    }
    if (rel) {
        if ((requested || play) && (action == MOVE || action == HOVER)) {
            float dx = x, dy = y;
            unsigned long hist = AMotionEvent_getHistorySize(event);
            for (unsigned long i = 0; i < hist; i++) {
                dx += AMotionEvent_getHistoricalX(event, 0, i);
                dy += AMotionEvent_getHistoricalY(event, 0, i);
            }
            move(dx, dy);
        }
    } else if (requested) {
        if (action == MOVE || action == HOVER) {
            float dx = AMotionEvent_getAxisValue(event, 27, 0);
            float dy = AMotionEvent_getAxisValue(event, 28, 0);
            unsigned long hist = AMotionEvent_getHistorySize(event);
            for (unsigned long i = 0; i < hist; i++) {
                dx += AMotionEvent_getHistoricalAxisValue(event, 27, 0, i);
                dy += AMotionEvent_getHistoricalAxisValue(event, 28, 0, i);
            }
            if (dx || dy) move(dx,dy);
            else if (lastAbsolute) move(x-prevX, y-prevY);
            prevX = x; prevY = y; lastAbsolute = true;
        }
    } else {
        mouse(0,0,x,y,0,0);
    }
    if (action == DOWN && !next) next = 1;
    if (action == UP) next = 0;
    buttonState(next);
    if (action == SCROLL) {
        float wheel = AMotionEvent_getAxisValue(event, 9, 0);
        // Throwback32 0.1.8 drops AXIS_VSCROLL. Embedded.transform encodes
        // it in the copy's edge flags so X/Y remain the pointing location.
        unsigned flags = AMotionEvent_getEdgeFlags(event);
        if ((flags >> 16) == 0x4d43) wheel = (short)flags / 256.0f;
        if (wheel && requested) wheelSteps += wheel > 0 ? -1 : 1;
        else if (wheel) menuWheel += wheel;
    }
    return 1;
}

static void appCommand(App *a, int cmd) {
    command(a, cmd);
    app = a;
    if (a->onInputEvent && a->onInputEvent != handle) {
        LOG("Input ready Android %d",a->activity->sdkVersion);
        input = a->onInputEvent;
        a->onInputEvent = handle;
    }
    if (cmd == 6 || cmd == 11) focus = true; // APP_CMD_GAINED_FOCUS
    if (cmd == 7 || cmd == 13 || cmd == 15) {
        focus = false;
        toolboxPending = false;
#ifndef STANDALONE_MC
        toolboxKeyDown = false;
#endif
        if (synthShift) {
            keyStates[0x10] = 0;
            synthShift = false;
        }
        menuWheel = 0;
        buttonState(0);
    }
    syncCapture();
    if (cmd == 15) {
        a->onInputEvent = input;
        app = 0;
    }
}

#ifdef STANDALONE_MC
static void patch_slot(uintptr_t addr, void *replacement) {
    uintptr_t page = addr & ~4095UL;
    if (mprotect((void *)page, 4096, 3 /* PROT_READ | PROT_WRITE */) == 0) {
        *(void **)addr = replacement;
    } else {
        LOG("mprotect failed at %p", (void *)addr);
    }
}

__attribute__((constructor)) static void registerControls(void) {
    Dl_info info;
    if (!dladdr((const void *)android_app_pre_exec_cmd, &info) || !info.dli_fbase) {
        LOG("dladdr failed for libminecraftpe.so");
        return;
    }
    uintptr_t base = (uintptr_t)info.dli_fbase;
    command   = (void (*)(App *, int))(base + 0x00b5e37d);
    update    = (void (*)(void *))(base + 0x00b83a49);
    keyMode   = (int (*)(void *))(base + 0x012e0999);
    mouseTick = (bool (*)(void *, void *))(base + 0x012e1575);
    showKb    = (void (*)(void *, const void *, int, bool, bool, bool, const void *))(base + 0x00b4b3e5);
    hideKb    = (void (*)(void *))(base + 0x00b4b52d);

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
    LOG("Standalone desktop controls installed (base=%p)", info.dli_fbase);
}
#else
__attribute__((constructor)) static void registerControls(void) {
    registerHook("android_app_pre_exec_cmd", appCommand, (void **)&command);
    registerHook("_ZN13MinecraftGame6updateEv", frame, (void **)&update);
    registerHook("_ZNK14KeyboardMapper12getInputModeEv", keyboardMode, (void **)&keyMode);
    registerHook("_ZN11MouseMapper4tickER15InputEventQueue", tickMouse, (void **)&mouseTick);
    registerHook("_ZN19AppPlatform_android12showKeyboardERKSsibbbRK4Vec2", onShowKeyboard, (void **)&showKb);
    registerHook("_ZN19AppPlatform_android12hideKeyboardEv", onHideKeyboard, (void **)&hideKb);
}
void tml_init(void *mod) {
    (void)mod;
    LOG("Desktop controls registered");
}
#endif
