// SPDX-License-Identifier: GPL-3.0-or-later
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
#define p_keyInputs (&keyInputs)
#define p_keyStates (keyStates)
#define HAVE_FN(fn) 1
#else
#include <stdint.h>
struct dl_phdr_info {
    uintptr_t dlpi_addr;
    const char *dlpi_name;
    const void *dlpi_phdr;
    uint16_t dlpi_phnum;
};
extern int dl_iterate_phdr(int (*callback)(struct dl_phdr_info *, unsigned long, void *), void *data);
extern int mprotect(void *, unsigned long, int);
typedef struct { signed char container; int index; } Slot;
typedef struct { int state; unsigned char key; unsigned char pad[3]; } KeyAction;
typedef struct { KeyAction *start, *finish, *end; } KeyVec;
static void (*mouse)(unsigned char, unsigned char, short, short, short, short);
static void (*relative)(unsigned char, unsigned char, short, short);
static bool (*grabbed)(void *);
static bool (*touchMode)(void *);
static void *(*localPlayer)(void *);
static void *(*supplies)(void *);
static Slot (*selected)(void *);
static void (*selectSlot)(void *, int, signed char);
static void (*resetTextBoxInhibit)(void *);
static void *(*appPlatform)(void);
static void (*direction)(void *, int, float, float, int, int);
static KeyVec *p_keyInputs;
static int *p_keyStates;
static void (*keyPushSlow)(KeyVec *, KeyAction *);
#define HAVE_FN(fn) ((fn) != 0)
#endif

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
    if (showKb) showKb(self, text, maxLen, limit, numbers, multiLine, pos);
}

static void onHideKeyboard(void *self) {
    textEditing = false;
    textMultiLine = false;
    LOG("hideKb");
    callActivityBool("setKeyboardMultiLine", false);
    if (hideKb) hideKb(self);
}

static void feedKey(unsigned char key, int state) {
    if (!p_keyInputs || !p_keyStates) return;
    if (p_keyInputs->finish != p_keyInputs->end) {
        KeyAction *slot = p_keyInputs->finish;
        slot->state = state;
        slot->key = key;
        slot->pad[0] = slot->pad[1] = slot->pad[2] = 0;
        p_keyInputs->finish = slot + 1;
    } else if (HAVE_FN(keyPushSlow)) {
        KeyAction act;
        act.state = state;
        act.key = key;
        act.pad[0] = act.pad[1] = act.pad[2] = 0;
        keyPushSlow(p_keyInputs, &act);
    }
    p_keyStates[key] = state;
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
    if (!HAVE_FN(relative)) return;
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
    if (desktop) return 1;
    return keyMode ? keyMode(self) : 0;
}

// The game's ARM build reads wheel values as unsigned chars. Deliver a signed
// wheel direction after MouseMapper has updated the pointer for hit testing.
static bool tickMouse(void *mapper, void *queue) {
    bool active = mouseTick ? mouseTick(mapper, queue) : false;
    if (!menuWheel || !HAVE_FN(direction)) return active;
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
    if (wheelSteps && HAVE_FN(grabbed) && grabbed(game) && HAVE_FN(localPlayer) && HAVE_FN(supplies) && HAVE_FN(selected) && HAVE_FN(selectSlot)) {
        void *player = localPlayer(game);
        void *inv = player ? supplies(player) : 0;
        if (inv) {
            Slot s = selected(inv);
            int index = (s.index + 9 + wheelSteps % 9) % 9;
            if (s.index >= 0 && s.index < 9) selectSlot(inv, index, s.container);
        }
    }
    wheelSteps = 0;
    if (update) update(game);
    bool now = HAVE_FN(grabbed) ? grabbed(game) : false;
    static int last = -1;
    int state = now | ((HAVE_FN(touchMode) ? touchMode(game) : 0) << 1);
    if (last != state) {
        LOG("grab=%d touch=%d", now, state >> 1);
        last = state;
    }
    bool wasPlay = play;
    play = now;
    if (play && HAVE_FN(resetTextBoxInhibit)) resetTextBoxInhibit(game);
    if (play && !wasPlay && HAVE_FN(appPlatform) && hideKb) {
        void *plat = appPlatform();
        if (plat) onHideKeyboard(plat);
    }
    syncCapture();
}

static void move(float dx, float dy) {
    if (!HAVE_FN(relative)) return;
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
                    if ((AKeyEvent_getMetaState(event) & 1) && p_keyStates && !p_keyStates[0x10]) {
                        p_keyStates[0x10] = 1;
                        synthShift = true;
                    }
                    feedKey(0x09, 1);
                } else if (action == UP) {
                    feedKey(0x09, 0);
                    if (synthShift && p_keyStates) {
                        p_keyStates[0x10] = 0;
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
    } else if (HAVE_FN(mouse)) {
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
    if (command) command(a, cmd);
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
        if (synthShift && p_keyStates) {
            p_keyStates[0x10] = 0;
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
#define ELF_MAGIC 0x464c457fU
#define PT_DYNAMIC 2
#define DT_NULL 0
#define DT_PLTRELSZ 2
#define DT_HASH 4
#define DT_STRTAB 5
#define DT_SYMTAB 6
#define DT_REL 17
#define DT_RELSZ 18
#define DT_JMPREL 23
#define DT_GNU_HASH 0x6ffffef5U

#define R_ARM_ABS32 2
#define R_ARM_GLOB_DAT 21
#define R_ARM_JUMP_SLOT 22
#define R_ARM_RELATIVE 23

typedef struct {
    uint32_t p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, p_align;
} Elf32_Phdr;

typedef struct {
    int32_t d_tag;
    uint32_t d_val;
} Elf32_Dyn;

typedef struct {
    uint32_t st_name, st_value, st_size;
    unsigned char st_info, st_other;
    uint16_t st_shndx;
} Elf32_Sym;

typedef struct {
    uint32_t r_offset, r_info;
} Elf32_Rel;

struct elf_module {
    const char *suffix;
    uintptr_t base;
    const char *strtab;
    const Elf32_Sym *symtab;
    const uint32_t *sysv_hash;
    const uint32_t *gnu_hash;
    const Elf32_Rel *rel;
    uint32_t rel_count;
    const Elf32_Rel *jmprel;
    uint32_t jmprel_count;
};

static bool str_eq(const char *a, const char *b) {
    if (!a || !b) return false;
    while (*a && *b) {
        if (*a != *b) return false;
        a++;
        b++;
    }
    return *a == *b;
}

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

static uintptr_t dyn_ptr(uintptr_t base, uint32_t val) {
    return val >= base ? (uintptr_t)val : base + (uintptr_t)val;
}

static uint32_t sysv_elf_hash(const char *name) {
    uint32_t h = 0, g;
    while (*name) {
        h = (h << 4) + (unsigned char)*name++;
        g = h & 0xf0000000U;
        if (g) h ^= g >> 24;
        h &= ~g;
    }
    return h;
}

static uint32_t gnu_elf_hash(const char *name) {
    uint32_t h = 5381U;
    while (*name) {
        h = (h << 5) + h + (unsigned char)*name++;
    }
    return h;
}

static void *elf_find_symbol(const struct elf_module *mod, const char *name) {
    if (!mod || !mod->base || !mod->symtab || !mod->strtab || !name) return 0;

    if (mod->sysv_hash) {
        uint32_t nbucket = mod->sysv_hash[0];
        uint32_t nchain = mod->sysv_hash[1];
        const uint32_t *buckets = mod->sysv_hash + 2;
        const uint32_t *chains = buckets + nbucket;
        if (nbucket > 0) {
            uint32_t idx = buckets[sysv_elf_hash(name) % nbucket];
            uint32_t guard = 0;
            while (idx != 0 && idx < nchain && guard++ < nchain) {
                const Elf32_Sym *sym = &mod->symtab[idx];
                if (sym->st_shndx != 0 && str_eq(mod->strtab + sym->st_name, name)) {
                    return (void *)(mod->base + sym->st_value);
                }
                idx = chains[idx];
            }
        }
    }

    if (mod->gnu_hash) {
        uint32_t nbuckets = mod->gnu_hash[0];
        uint32_t symoffset = mod->gnu_hash[1];
        uint32_t bloom_size = mod->gnu_hash[2];
        uint32_t bloom_shift = mod->gnu_hash[3];
        const uint32_t *bloom = mod->gnu_hash + 4;
        const uint32_t *buckets = bloom + bloom_size;
        const uint32_t *chain = buckets + nbuckets;
        if (nbuckets > 0 && bloom_size > 0) {
            uint32_t h = gnu_elf_hash(name);
            uint32_t word = bloom[(h / 32U) % bloom_size];
            uint32_t mask = (1U << (h & 31U)) | (1U << ((h >> bloom_shift) & 31U));
            if ((word & mask) == mask) {
                uint32_t idx = buckets[h % nbuckets];
                if (idx >= symoffset) {
                    for (;;) {
                        const Elf32_Sym *sym = &mod->symtab[idx];
                        uint32_t ch = chain[idx - symoffset];
                        if ((ch & ~1U) == (h & ~1U) && sym->st_shndx != 0 &&
                            str_eq(mod->strtab + sym->st_name, name)) {
                            return (void *)(mod->base + sym->st_value);
                        }
                        if (ch & 1U) break;
                        idx++;
                    }
                }
            }
        }
    }

    return 0;
}

static void patch_slot(uintptr_t addr, void *replacement) {
    uintptr_t page = addr & ~4095UL;
    if (mprotect((void *)page, 4096, 3 /* PROT_READ | PROT_WRITE */) == 0) {
        *(void **)addr = replacement;
    } else {
        LOG("mprotect failed at %p", (void *)addr);
    }
}

static int patch_rel_table(
    const struct elf_module *mod,
    const Elf32_Rel *table,
    uint32_t count,
    const char *name,
    void *orig,
    void *replacement
) {
    int patched = 0;
    if (!table || !count) return 0;
    for (uint32_t i = 0; i < count; i++) {
        uint32_t type = table[i].r_info & 0xffU;
        uint32_t sym_idx = table[i].r_info >> 8;
        uintptr_t slot = mod->base + table[i].r_offset;
        if (type == R_ARM_RELATIVE) {
            if (*(void **)slot == orig) {
                patch_slot(slot, replacement);
                patched++;
            }
        } else if (type == R_ARM_JUMP_SLOT || type == R_ARM_GLOB_DAT || type == R_ARM_ABS32) {
            bool match = false;
            if (sym_idx != 0 && mod->symtab && mod->strtab) {
                match = str_eq(mod->strtab + mod->symtab[sym_idx].st_name, name);
            }
            if (!match && *(void **)slot == orig) {
                match = true;
            }
            if (match) {
                patch_slot(slot, replacement);
                patched++;
            }
        }
    }
    return patched;
}

static int elf_hook_symbol(
    const struct elf_module *mod,
    const char *name,
    void *replacement,
    void **orig_out
) {
    void *orig = elf_find_symbol(mod, name);
    if (!orig) {
        LOG("Symbol not found for hook: %s", name);
        return 0;
    }
    *orig_out = orig;
    int patched = 0;
    patched += patch_rel_table(mod, mod->rel, mod->rel_count, name, orig, replacement);
    patched += patch_rel_table(mod, mod->jmprel, mod->jmprel_count, name, orig, replacement);
    if (!patched) {
        LOG("No relocation slots patched for %s (orig=%p)", name, orig);
    }
    return patched;
}

static int find_elf_cb(struct dl_phdr_info *info, unsigned long size, void *data) {
    (void)size;
    struct elf_module *mod = (struct elf_module *)data;
    if (!info || !info->dlpi_name || !info->dlpi_addr || !info->dlpi_phdr) return 0;
    if (!ends_with(info->dlpi_name, mod->suffix)) return 0;

    mod->base = info->dlpi_addr;
    const Elf32_Phdr *phdrs = (const Elf32_Phdr *)info->dlpi_phdr;
    for (uint16_t i = 0; i < info->dlpi_phnum; i++) {
        if (phdrs[i].p_type != PT_DYNAMIC) continue;
        const Elf32_Dyn *dyn = (const Elf32_Dyn *)(mod->base + phdrs[i].p_vaddr);
        uint32_t rel_sz = 0, pltrel_sz = 0;
        for (const Elf32_Dyn *d = dyn; d->d_tag != DT_NULL; d++) {
            switch (d->d_tag) {
                case DT_STRTAB: mod->strtab = (const char *)dyn_ptr(mod->base, d->d_val); break;
                case DT_SYMTAB: mod->symtab = (const Elf32_Sym *)dyn_ptr(mod->base, d->d_val); break;
                case DT_HASH: mod->sysv_hash = (const uint32_t *)dyn_ptr(mod->base, d->d_val); break;
                case DT_GNU_HASH: mod->gnu_hash = (const uint32_t *)dyn_ptr(mod->base, d->d_val); break;
                case DT_REL: mod->rel = (const Elf32_Rel *)dyn_ptr(mod->base, d->d_val); break;
                case DT_RELSZ: rel_sz = d->d_val; break;
                case DT_JMPREL: mod->jmprel = (const Elf32_Rel *)dyn_ptr(mod->base, d->d_val); break;
                case DT_PLTRELSZ: pltrel_sz = d->d_val; break;
                default: break;
            }
        }
        mod->rel_count = rel_sz / sizeof(Elf32_Rel);
        mod->jmprel_count = pltrel_sz / sizeof(Elf32_Rel);
        break;
    }
    return 1;
}

static bool find_elf_module(const char *suffix, struct elf_module *mod) {
    mod->suffix = suffix;
    mod->base = 0;
    mod->strtab = 0;
    mod->symtab = 0;
    mod->sysv_hash = 0;
    mod->gnu_hash = 0;
    mod->rel = 0;
    mod->rel_count = 0;
    mod->jmprel = 0;
    mod->jmprel_count = 0;
    dl_iterate_phdr(find_elf_cb, mod);
    return mod->base != 0;
}

__attribute__((constructor)) static void registerControls(void) {
    struct elf_module mc;
    if (!find_elf_module("libminecraftpe.so", &mc) || *(const uint32_t *)mc.base != ELF_MAGIC) {
        LOG("libminecraftpe.so not loaded yet");
        return;
    }

    mouse               = (void (*)(unsigned char, unsigned char, short, short, short, short))elf_find_symbol(&mc, "_ZN5Mouse4feedEccssss");
    relative            = (void (*)(unsigned char, unsigned char, short, short))elf_find_symbol(&mc, "_ZN5Mouse12feedRelativeEccss");
    grabbed             = (bool (*)(void *))elf_find_symbol(&mc, "_ZNK13MinecraftGame15getMouseGrabbedEv");
    touchMode           = (bool (*)(void *))elf_find_symbol(&mc, "_ZN13MinecraftGame14useTouchscreenEv");
    localPlayer         = (void *(*)(void *))elf_find_symbol(&mc, "_ZN13MinecraftGame21getPrimaryLocalPlayerEv");
    supplies            = (void *(*)(void *))elf_find_symbol(&mc, "_ZNK6Player11getSuppliesEv");
    selected            = (Slot (*)(void *))elf_find_symbol(&mc, "_ZNK20PlayerInventoryProxy15getSelectedSlotEv");
    selectSlot          = (void (*)(void *, int, signed char))elf_find_symbol(&mc, "_ZN20PlayerInventoryProxy10selectSlotEi11ContainerID");
    resetTextBoxInhibit = (void (*)(void *))elf_find_symbol(&mc, "_ZN13MinecraftGame33resetInhibitInputDueToTextBoxModeEv");
    appPlatform         = (void *(*)(void))elf_find_symbol(&mc, "_ZN11AppPlatform9singletonEv");
    direction           = (void (*)(void *, int, float, float, int, int))elf_find_symbol(&mc, "_ZN15InputEventQueue16enqueueDirectionE11DirectionIdff11FocusImpacti");
    p_keyInputs         = (KeyVec *)elf_find_symbol(&mc, "_ZN8Keyboard7_inputsE");
    p_keyStates         = (int *)elf_find_symbol(&mc, "_ZN8Keyboard7_statesE");
    keyPushSlow         = (void (*)(KeyVec *, KeyAction *))elf_find_symbol(&mc, "_ZNSt6vectorI14KeyboardActionSaIS0_EE19_M_emplace_back_auxIJS0_EEEvDpOT_");

    int total = 0;
    total += elf_hook_symbol(&mc, "android_app_pre_exec_cmd", (void *)appCommand, (void **)&command);
    total += elf_hook_symbol(&mc, "_ZN13MinecraftGame6updateEv", (void *)frame, (void **)&update);
    total += elf_hook_symbol(&mc, "_ZNK14KeyboardMapper12getInputModeEv", (void *)keyboardMode, (void **)&keyMode);
    total += elf_hook_symbol(&mc, "_ZN11MouseMapper4tickER15InputEventQueue", (void *)tickMouse, (void **)&mouseTick);
    total += elf_hook_symbol(&mc, "_ZN19AppPlatform_android12showKeyboardERKSsibbbRK4Vec2", (void *)onShowKeyboard, (void **)&showKb);
    total += elf_hook_symbol(&mc, "_ZN19AppPlatform_android12hideKeyboardEv", (void *)onHideKeyboard, (void **)&hideKb);
    LOG("Standalone dynamic desktop controls installed (base=%p slots=%d)", (void *)mc.base, total);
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
