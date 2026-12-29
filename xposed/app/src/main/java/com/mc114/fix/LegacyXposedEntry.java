// SPDX-License-Identifier: GPL-3.0-or-later
package com.mc114.fix;

import android.app.Activity;
import android.app.NativeActivity;
import android.os.Bundle;
import android.text.Editable;
import android.view.KeyEvent;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.TextView;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.concurrent.atomic.AtomicBoolean;

import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.IXposedHookZygoteInit;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XC_MethodReplacement;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/**
 * Legacy Xposed API 82 module entry for MCPE 1.1.4.51 (vanilla and Toolbox 4.3).
 *
 * Uses self-contained ARMv7 GOT/vtable hooking in libmcpe_desktop.so so it runs
 * on Android 5.0+ classic Xposed, EdXposed, LSPosed, and TaiChi without relying
 * on LSPosed API 102 native hook entries.
 */
public final class LegacyXposedEntry implements IXposedHookZygoteInit, IXposedHookLoadPackage {
    private static final String TAG = "MCDesktopXposed";
    private static final String MC_ACTIVITY = "com.mojang.minecraftpe.MainActivity";
    private static final String STOCK_EDITOR = "com.mojang.minecraftpe.TextInputProxyEditTextbox";
    private static final String STOCK_EDITOR_ACTION = "com.mojang.minecraftpe.MainActivity$2";
    private static final String TB_CUSTOM_EDITOR = "com.mojang.minecraftpe.MainActivity$CustomEditText";
    private static final String TB_TEXT_WATCHER = "com.mojang.minecraftpe.MainActivity$5$1";
    private static final String TOOLBOX_PKG = "io.mrarm.mctoolbox";

    private static volatile String modulePath;
    private final AtomicBoolean hooked = new AtomicBoolean(false);

    @Override
    public void initZygote(StartupParam startupParam) {
        modulePath = startupParam.modulePath;
    }

    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam lpparam) {
        if (lpparam == null || lpparam.classLoader == null) return;
        String pkg = lpparam.packageName;
        ClassLoader cl = lpparam.classLoader;

        Class<?> mainClass = tryLoad(cl, MC_ACTIVITY);
        if (isMinecraftMainActivity(mainClass)) {
            NativeBridge.init(modulePath);
            hookMainActivity(mainClass, cl);
            return;
        }

        // Toolbox 4.3 loads metal.apk dynamically via a custom ClassLoader.
        if (TOOLBOX_PKG.equals(pkg) || tryLoad(cl, "io.mrarm.mctoolbox.MainActivity") != null) {
            NativeBridge.init(modulePath);
            Method onCreate = findMethod(NativeActivity.class, "onCreate", Bundle.class);
            if (onCreate != null) {
                XposedBridge.hookMethod(onCreate, new XC_MethodHook() {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam param) {
                        Object self = param.thisObject;
                        if (self != null && isMinecraftMainActivity(self.getClass())) {
                            NativeBridge.tryHookNative();
                            NativeBridge.setActivity((Activity) self, findMethod(self.getClass(), "hideKeyboard"));
                            hookMainActivity(self.getClass(), self.getClass().getClassLoader());
                        }
                    }

                    @Override
                    protected void afterHookedMethod(MethodHookParam param) {
                        Object self = param.thisObject;
                        if (self != null && isMinecraftMainActivity(self.getClass())) {
                            NativeBridge.tryHookNative();
                            NativeBridge.setActivity((Activity) self, findMethod(self.getClass(), "hideKeyboard"));
                        }
                    }
                });
                logI("Installed Toolbox dynamic loader hook for " + pkg);
            }
        }
    }

    private static boolean isMinecraftMainActivity(Class<?> cls) {
        return cls != null
                && MC_ACTIVITY.equals(cls.getName())
                && NativeActivity.class.isAssignableFrom(cls)
                && findMethod(cls, "nativeReturnKeyPressed") != null
                && findMethod(cls, "nativeTypeCharacter", String.class) != null
                && findMethod(cls, "hideKeyboard") != null;
    }

    private void hookMainActivity(Class<?> mainClass, ClassLoader cl) {
        if (!hooked.compareAndSet(false, true)) return;
        logI("Hooking " + mainClass.getName());

        final Method hideKeyboard = findMethod(mainClass, "hideKeyboard");
        final Method nativeReturn = findMethod(mainClass, "nativeReturnKeyPressed");
        final Method nativeTypeChar = findMethod(mainClass, "nativeTypeCharacter", String.class);
        final Field kbCursorPosField = findField(mainClass, "kbCursorPos");
        final Field stockWidgetField = findField(mainClass, "textInputWidget");

        // 1. Lifecycle & pointer capture recovery (no dispatchTouchEvent hook: zero touch overhead)
        Method onCreate = findMethod(mainClass, "onCreate", Bundle.class);
        if (onCreate != null) {
            XposedBridge.hookMethod(onCreate, new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    NativeBridge.init(modulePath);
                    NativeBridge.tryHookNative();
                    NativeBridge.setActivity((Activity) param.thisObject, hideKeyboard);
                }

                @Override
                protected void afterHookedMethod(MethodHookParam param) {
                    NativeBridge.tryHookNative();
                    NativeBridge.setActivity((Activity) param.thisObject, hideKeyboard);
                }
            });
        }

        Method onPause = findMethod(mainClass, "onPause");
        if (onPause != null) {
            XposedBridge.hookMethod(onPause, new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    NativeBridge.releaseCapture((Activity) param.thisObject);
                }
            });
        }

        Method onFocus = findMethod(mainClass, "onWindowFocusChanged", boolean.class);
        if (onFocus != null) {
            XposedBridge.hookMethod(onFocus, new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    Activity activity = (Activity) param.thisObject;
                    NativeBridge.setActivity(activity, hideKeyboard);
                    boolean hasFocus = Boolean.TRUE.equals(param.args[0]);
                    if (!hasFocus) {
                        NativeBridge.releaseCapture(activity);
                    } else {
                        NativeBridge.onWindowFocusGained(activity);
                    }
                }
            });
        }

        // 2. Android 5-16 haptics
        Method vibrate = findMethod(mainClass, "vibrate", int.class);
        if (vibrate != null) {
            XposedBridge.hookMethod(vibrate, new XC_MethodReplacement() {
                @Override
                protected Object replaceHookedMethod(MethodHookParam param) {
                    Activity activity = (Activity) param.thisObject;
                    int ms = (Integer) param.args[0];
                    HapticsHelper.pulse(activity, ms);
                    return null;
                }
            });
        }

        // 3. Stock MCPE 1.1.4.51 editor hooks
        hookStockEditor(mainClass, cl, stockWidgetField, nativeReturn, nativeTypeChar);

        // 4. Toolbox 4.3 metal.apk CustomEditText hooks
        hookToolboxCustomEditor(mainClass, cl, kbCursorPosField, nativeReturn, nativeTypeChar);
    }

    private void hookStockEditor(
            Class<?> mainClass,
            ClassLoader cl,
            final Field stockWidgetField,
            final Method nativeReturn,
            final Method nativeTypeChar
    ) {
        Method getCursorPos = findMethod(mainClass, "getCursorPosition");
        if (getCursorPos != null && stockWidgetField != null) {
            XposedBridge.hookMethod(getCursorPos, new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) throws Throwable {
                    Object widget = stockWidgetField.get(param.thisObject);
                    if (widget instanceof EditText) {
                        EditText editor = (EditText) widget;
                        Editable text = editor.getText();
                        int sel = editor.getSelectionStart();
                        if (sel >= 0) {
                            param.setResult(CaretMath.caretOffset(text, sel));
                        }
                    }
                }
            });
        }

        Class<?> editorActionCls = tryLoad(cl, STOCK_EDITOR_ACTION);
        if (editorActionCls != null) {
            Method onEditorAction = findMethod(editorActionCls, "onEditorAction",
                    TextView.class, int.class, KeyEvent.class);
            final Field outerField = findField(editorActionCls, "this$0");
            if (onEditorAction != null && outerField != null) {
                XposedBridge.hookMethod(onEditorAction, new XC_MethodHook() {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam param) throws Throwable {
                        int actionId = (Integer) param.args[1];
                        if ((actionId & EditorInfo.IME_MASK_ACTION) == EditorInfo.IME_ACTION_NEXT) {
                            Object activity = outerField.get(param.thisObject);
                            sendReturn(activity, nativeReturn, nativeTypeChar);
                            if (NativeBridge.isMultiLine() && param.args[0] instanceof EditText) {
                                CaretMath.insertNewline((EditText) param.args[0]);
                            }
                            param.setResult(Boolean.TRUE);
                        }
                    }
                });
            }
        }

        Class<?> stockEditorCls = tryLoad(cl, STOCK_EDITOR);
        if (stockEditorCls != null) {
            Method onKeyPreIme = findMethod(stockEditorCls, "onKeyPreIme", int.class, KeyEvent.class);
            if (onKeyPreIme != null) {
                XposedBridge.hookMethod(onKeyPreIme, new XC_MethodHook() {
                    @Override
                    protected void beforeHookedMethod(MethodHookParam param) {
                        int keyCode = (Integer) param.args[0];
                        KeyEvent ev = (KeyEvent) param.args[1];
                        if (ev != null && ev.getAction() == KeyEvent.ACTION_DOWN
                                && param.thisObject instanceof EditText) {
                            EditText ed = (EditText) param.thisObject;
                            if (keyCode == KeyEvent.KEYCODE_DPAD_LEFT) {
                                param.setResult(CaretMath.moveHorizontal(ed, false));
                            } else if (keyCode == KeyEvent.KEYCODE_DPAD_RIGHT) {
                                param.setResult(CaretMath.moveHorizontal(ed, true));
                            } else if (NativeBridge.isMultiLine() && keyCode == KeyEvent.KEYCODE_DPAD_UP) {
                                param.setResult(CaretMath.moveVertical(ed, false));
                            } else if (NativeBridge.isMultiLine() && keyCode == KeyEvent.KEYCODE_DPAD_DOWN) {
                                param.setResult(CaretMath.moveVertical(ed, true));
                            }
                        }
                    }
                });
            }
        }
    }

    private void hookToolboxCustomEditor(
            Class<?> mainClass,
            ClassLoader cl,
            final Field kbCursorPosField,
            final Method nativeReturn,
            final Method nativeTypeChar
    ) {
        final Class<?> customCls = tryLoad(cl, TB_CUSTOM_EDITOR);
        if (customCls == null) return;

        final Field activityField = findField(customCls, "activity");
        Method onEditorAction = findMethod(customCls, "onEditorAction", int.class);
        if (onEditorAction != null && activityField != null) {
            XposedBridge.hookMethod(onEditorAction, new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) throws Throwable {
                    int actionCode = (Integer) param.args[0];
                    if ((actionCode & EditorInfo.IME_MASK_ACTION) == EditorInfo.IME_ACTION_NEXT) {
                        Object self = param.thisObject;
                        Object activity = activityField.get(self);
                        sendReturn(activity, nativeReturn, nativeTypeChar);
                        if (NativeBridge.isMultiLine() && self instanceof EditText) {
                            CaretMath.insertNewline((EditText) self);
                        }
                        param.setResult(null);
                    }
                }
            });
        }

        Method onSelChanged = findMethod(customCls, "onSelectionChanged", int.class, int.class);
        if (onSelChanged != null && activityField != null && kbCursorPosField != null) {
            XposedBridge.hookMethod(onSelChanged, new XC_MethodHook() {
                @Override
                protected void afterHookedMethod(MethodHookParam param) throws Throwable {
                    Object self = param.thisObject;
                    Object activity = activityField.get(self);
                    if (activity != null && self instanceof EditText) {
                        int selStart = (Integer) param.args[0];
                        kbCursorPosField.setInt(activity, CaretMath.caretOffset(((EditText) self).getText(), selStart));
                    }
                }
            });
        }

        // Handle Enter and D-pad navigation on unpatched CustomEditText (e.g. --merge-toolbox APKs).
        Method tvOnKeyDown = findMethod(TextView.class, "onKeyDown", int.class, KeyEvent.class);
        if (tvOnKeyDown != null) {
            XposedBridge.hookMethod(tvOnKeyDown, new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    Object self = param.thisObject;
                    if (!customCls.isInstance(self)) return;
                    int keyCode = (Integer) param.args[0];
                    EditText ed = (EditText) self;
                    if (keyCode == KeyEvent.KEYCODE_ENTER || keyCode == KeyEvent.KEYCODE_NUMPAD_ENTER) {
                        ed.onEditorAction(EditorInfo.IME_ACTION_NEXT);
                        param.setResult(Boolean.TRUE);
                    } else if (keyCode == KeyEvent.KEYCODE_DPAD_LEFT) {
                        param.setResult(CaretMath.moveHorizontal(ed, false));
                    } else if (keyCode == KeyEvent.KEYCODE_DPAD_RIGHT) {
                        param.setResult(CaretMath.moveHorizontal(ed, true));
                    } else if (NativeBridge.isMultiLine() && keyCode == KeyEvent.KEYCODE_DPAD_UP) {
                        param.setResult(CaretMath.moveVertical(ed, false));
                    } else if (NativeBridge.isMultiLine() && keyCode == KeyEvent.KEYCODE_DPAD_DOWN) {
                        param.setResult(CaretMath.moveVertical(ed, true));
                    }
                }
            });
        }

        Method tvOnKeyUp = findMethod(TextView.class, "onKeyUp", int.class, KeyEvent.class);
        if (tvOnKeyUp != null) {
            XposedBridge.hookMethod(tvOnKeyUp, new XC_MethodHook() {
                @Override
                protected void beforeHookedMethod(MethodHookParam param) {
                    Object self = param.thisObject;
                    if (!customCls.isInstance(self)) return;
                    int keyCode = (Integer) param.args[0];
                    if (keyCode == KeyEvent.KEYCODE_ENTER || keyCode == KeyEvent.KEYCODE_NUMPAD_ENTER
                            || keyCode == KeyEvent.KEYCODE_DPAD_LEFT || keyCode == KeyEvent.KEYCODE_DPAD_RIGHT
                            || (NativeBridge.isMultiLine() && (keyCode == KeyEvent.KEYCODE_DPAD_UP
                            || keyCode == KeyEvent.KEYCODE_DPAD_DOWN))) {
                        param.setResult(Boolean.TRUE);
                    }
                }
            });
        }

        // Guard against Mojang's trailing-'\n' nativeSetTextboxText bug in MainActivity$5$1.
        Class<?> watcherCls = tryLoad(cl, TB_TEXT_WATCHER);
        final Field kbInputField = findField(mainClass, "keyboardInput");
        final Method nativeSetText = findMethod(mainClass, "nativeSetTextboxText", String.class);
        if (watcherCls != null && kbInputField != null && nativeSetText != null) {
            Method onTextChanged = findMethod(watcherCls, "onTextChanged",
                    CharSequence.class, int.class, int.class, int.class);
            final Field outer1Field = findField(watcherCls, "this$1");
            if (onTextChanged != null && outer1Field != null) {
                final Field outer0Field = findField(outer1Field.getType(), "this$0");
                if (outer0Field != null) {
                    XposedBridge.hookMethod(onTextChanged, new XC_MethodHook() {
                        @Override
                        protected void beforeHookedMethod(MethodHookParam param) throws Throwable {
                            Object outer1 = outer1Field.get(param.thisObject);
                            Object activity = outer1 != null ? outer0Field.get(outer1) : null;
                            Object widget = activity != null ? kbInputField.get(activity) : null;
                            if (!(widget instanceof EditText)) return;
                            EditText ed = (EditText) widget;
                            Editable editable = ed.getText();
                            String text = editable != null ? editable.toString() : "";
                            int start = (Integer) param.args[1];
                            int before = (Integer) param.args[2];
                            int count = (Integer) param.args[3];
                            String sanitized = CaretMath.sanitizeTrailingNewline(text, start, before, count, () -> {
                                if (nativeTypeChar != null) {
                                    try {
                                        XposedBridge.invokeOriginalMethod(nativeTypeChar, activity, new Object[]{"\b"});
                                    } catch (Throwable ignored) {}
                                }
                            });
                            if (sanitized != null) {
                                XposedBridge.invokeOriginalMethod(nativeSetText, activity, new Object[]{sanitized});
                            }
                            param.setResult(null);
                        }
                    });
                }
            }
        }
    }

    private void sendReturn(Object activity, Method nativeReturn, Method nativeTypeChar) {
        if (activity == null) return;
        try {
            if (nativeReturn != null) {
                XposedBridge.invokeOriginalMethod(nativeReturn, activity, new Object[0]);
            }
            if (!NativeBridge.isMultiLine() && nativeTypeChar != null) {
                XposedBridge.invokeOriginalMethod(nativeTypeChar, activity, new Object[]{"\n"});
            }
        } catch (Throwable t) {
            logW("Failed to send return key to MCPE", t);
        }
    }

    private static void logI(String msg) {
        XposedBridge.log(TAG + ": " + msg);
    }

    private static void logW(String msg, Throwable t) {
        XposedBridge.log(TAG + ": " + msg);
        XposedBridge.log(t);
    }

    private static Class<?> tryLoad(ClassLoader cl, String name) {
        try {
            return cl.loadClass(name);
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static Method findMethod(Class<?> cls, String name, Class<?>... params) {
        try {
            Method m = cls.getDeclaredMethod(name, params);
            m.setAccessible(true);
            return m;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static Field findField(Class<?> cls, String name) {
        try {
            Field f = cls.getDeclaredField(name);
            f.setAccessible(true);
            return f;
        } catch (Throwable ignored) {
            return null;
        }
    }
}
