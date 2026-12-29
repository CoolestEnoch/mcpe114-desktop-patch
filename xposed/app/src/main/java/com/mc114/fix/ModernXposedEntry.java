// SPDX-License-Identifier: GPL-3.0-or-later
package com.mc114.fix;

import android.app.Activity;
import android.app.NativeActivity;
import android.os.Bundle;
import android.text.Editable;
import android.util.Log;
import android.view.KeyEvent;
import android.view.inputmethod.EditorInfo;
import android.widget.EditText;
import android.widget.TextView;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.concurrent.atomic.AtomicBoolean;

import io.github.libxposed.api.XposedInterface;
import io.github.libxposed.api.XposedModule;

/**
 * Modern LSPosed API 102 module entry for MCPE 1.1.4.51 (vanilla and Toolbox 4.3).
 *
 * Strictly isolated from LegacyXposedEntry (no de.robv.android.xposed references).
 * Shares NativeBridge and self-contained ARMv7 GOT/vtable hooking in libmcpe_desktop.so.
 */
public final class ModernXposedEntry extends XposedModule {
    private static final String TAG = "MCDesktopXposed";
    private static final String MC_ACTIVITY = "com.mojang.minecraftpe.MainActivity";
    private static final String STOCK_EDITOR = "com.mojang.minecraftpe.TextInputProxyEditTextbox";
    private static final String STOCK_EDITOR_ACTION = "com.mojang.minecraftpe.MainActivity$2";
    private static final String TB_CUSTOM_EDITOR = "com.mojang.minecraftpe.MainActivity$CustomEditText";
    private static final String TB_TEXT_WATCHER = "com.mojang.minecraftpe.MainActivity$5$1";
    private static final String TOOLBOX_PKG = "io.mrarm.mctoolbox";

    private final AtomicBoolean hooked = new AtomicBoolean(false);

    public ModernXposedEntry() {
        super();
    }

    @Override
    public void onModuleLoaded(ModuleLoadedParam param) {
        log(Log.INFO, TAG, "Loaded in " + param.getProcessName() + " (api=" + getApiVersion() + ")");
    }

    @Override
    public void onPackageReady(PackageReadyParam param) {
        String pkg = param.getPackageName();
        ClassLoader cl = param.getClassLoader();

        Class<?> mainClass = tryLoad(cl, MC_ACTIVITY);
        if (isMinecraftMainActivity(mainClass)) {
            NativeBridge.init(null);
            NativeBridge.tryHookNative();
            hookMainActivity(mainClass, cl);
            return;
        }

        // Toolbox 4.3 loads metal.apk dynamically via a custom ClassLoader.
        if (TOOLBOX_PKG.equals(pkg) || tryLoad(cl, "io.mrarm.mctoolbox.MainActivity") != null) {
            NativeBridge.init(null);
            try {
                Method onCreate = NativeActivity.class.getDeclaredMethod("onCreate", Bundle.class);
                hook(onCreate)
                        .setId("tb_catch_main_activity")
                        .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                        .intercept(chain -> {
                            Object self = chain.getThisObject();
                            if (self != null && isMinecraftMainActivity(self.getClass())) {
                                Activity act = (Activity) self;
                                Method hideKb = findMethod(self.getClass(), "hideKeyboard");
                                NativeBridge.tryHookNative();
                                NativeBridge.setActivity(act, hideKb);
                                hookMainActivity(self.getClass(), self.getClass().getClassLoader());
                            }
                            Object result = chain.proceed();
                            if (self != null && isMinecraftMainActivity(self.getClass())) {
                                NativeBridge.tryHookNative();
                                NativeBridge.setActivity((Activity) self, findMethod(self.getClass(), "hideKeyboard"));
                            }
                            return result;
                        });
                log(Log.INFO, TAG, "Installed Toolbox dynamic loader hook for " + pkg);
            } catch (Throwable t) {
                log(Log.WARN, TAG, "Failed to hook NativeActivity.onCreate", t);
            }
            return;
        }

        detach();
    }

    private static boolean isMinecraftMainActivity(Class<?> cls) {
        return cls != null
                && MC_ACTIVITY.equals(cls.getName())
                && NativeActivity.class.isAssignableFrom(cls)
                && findMethod(cls, "nativeReturnKeyPressed") != null
                && findMethod(cls, "nativeTypeCharacter", String.class) != null
                && findMethod(cls, "hideKeyboard") != null;
    }

    @Override
    public boolean onHotReloading(HotReloadingParam param) {
        return false;
    }

    private void hookMainActivity(Class<?> mainClass, ClassLoader cl) {
        if (!hooked.compareAndSet(false, true)) return;
        log(Log.INFO, TAG, "Hooking " + mainClass.getName());

        Method hideKeyboard = findMethod(mainClass, "hideKeyboard");
        Method nativeReturn = findMethod(mainClass, "nativeReturnKeyPressed");
        Method nativeTypeChar = findMethod(mainClass, "nativeTypeCharacter", String.class);
        Field kbCursorPosField = findField(mainClass, "kbCursorPos");
        Field stockWidgetField = findField(mainClass, "textInputWidget");

        // 1. Lifecycle & pointer capture recovery (no dispatchTouchEvent hook: zero touch overhead)
        Method onCreate = findMethod(mainClass, "onCreate", Bundle.class);
        if (onCreate != null) {
            hook(onCreate)
                    .setId("mc_on_create")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        Activity activity = (Activity) chain.getThisObject();
                        NativeBridge.init(null);
                        NativeBridge.tryHookNative();
                        NativeBridge.setActivity(activity, hideKeyboard);
                        Object result = chain.proceed();
                        NativeBridge.tryHookNative();
                        NativeBridge.setActivity(activity, hideKeyboard);
                        return result;
                    });
        }

        Method onPause = findMethod(mainClass, "onPause");
        if (onPause != null) {
            hook(onPause)
                    .setId("mc_on_pause")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        NativeBridge.releaseCapture((Activity) chain.getThisObject());
                        return chain.proceed();
                    });
        }

        Method onFocus = findMethod(mainClass, "onWindowFocusChanged", boolean.class);
        if (onFocus != null) {
            hook(onFocus)
                    .setId("mc_on_window_focus")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        Activity activity = (Activity) chain.getThisObject();
                        NativeBridge.setActivity(activity, hideKeyboard);
                        boolean hasFocus = Boolean.TRUE.equals(chain.getArg(0));
                        if (!hasFocus) {
                            NativeBridge.releaseCapture(activity);
                        } else {
                            NativeBridge.onWindowFocusGained(activity);
                        }
                        return chain.proceed();
                    });
        }

        // 2. Android 5-16 haptics
        Method vibrate = findMethod(mainClass, "vibrate", int.class);
        if (vibrate != null) {
            hook(vibrate)
                    .setId("mc_vibrate")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        Activity activity = (Activity) chain.getThisObject();
                        int ms = (Integer) chain.getArg(0);
                        HapticsHelper.pulse(activity, ms);
                        return null;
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
            Field stockWidgetField,
            Method nativeReturn,
            Method nativeTypeChar
    ) {
        Method getCursorPos = findMethod(mainClass, "getCursorPosition");
        if (getCursorPos != null && stockWidgetField != null) {
            hook(getCursorPos)
                    .setId("mc_stock_cursor_pos")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        Object activity = chain.getThisObject();
                        Object widget = stockWidgetField.get(activity);
                        if (widget instanceof EditText) {
                            EditText editor = (EditText) widget;
                            Editable text = editor.getText();
                            int sel = editor.getSelectionStart();
                            if (sel >= 0) return CaretMath.caretOffset(text, sel);
                        }
                        return chain.proceed();
                    });
        }

        Class<?> editorActionCls = tryLoad(cl, STOCK_EDITOR_ACTION);
        if (editorActionCls != null) {
            Method onEditorAction = findMethod(editorActionCls, "onEditorAction",
                    TextView.class, int.class, KeyEvent.class);
            Field outerField = findField(editorActionCls, "this$0");
            if (onEditorAction != null && outerField != null) {
                hook(onEditorAction)
                        .setId("mc_stock_editor_action")
                        .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                        .intercept(chain -> {
                            int actionId = (Integer) chain.getArg(1);
                            if ((actionId & EditorInfo.IME_MASK_ACTION) == EditorInfo.IME_ACTION_NEXT) {
                                Object activity = outerField.get(chain.getThisObject());
                                sendReturn(activity, nativeReturn, nativeTypeChar);
                                if (NativeBridge.isMultiLine() && chain.getArg(0) instanceof EditText) {
                                    CaretMath.insertNewline((EditText) chain.getArg(0));
                                }
                                return Boolean.TRUE;
                            }
                            return chain.proceed();
                        });
            }
        }

        Class<?> stockEditorCls = tryLoad(cl, STOCK_EDITOR);
        if (stockEditorCls != null) {
            Method onKeyPreIme = findMethod(stockEditorCls, "onKeyPreIme", int.class, KeyEvent.class);
            if (onKeyPreIme != null) {
                hook(onKeyPreIme)
                        .setId("mc_stock_key_pre_ime")
                        .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                        .intercept(chain -> {
                            int keyCode = (Integer) chain.getArg(0);
                            KeyEvent ev = (KeyEvent) chain.getArg(1);
                            if (ev != null && ev.getAction() == KeyEvent.ACTION_DOWN
                                    && chain.getThisObject() instanceof EditText) {
                                EditText ed = (EditText) chain.getThisObject();
                                if (keyCode == KeyEvent.KEYCODE_DPAD_LEFT) return CaretMath.moveHorizontal(ed, false);
                                if (keyCode == KeyEvent.KEYCODE_DPAD_RIGHT) return CaretMath.moveHorizontal(ed, true);
                                if (NativeBridge.isMultiLine() && keyCode == KeyEvent.KEYCODE_DPAD_UP) {
                                    return CaretMath.moveVertical(ed, false);
                                }
                                if (NativeBridge.isMultiLine() && keyCode == KeyEvent.KEYCODE_DPAD_DOWN) {
                                    return CaretMath.moveVertical(ed, true);
                                }
                            }
                            return chain.proceed();
                        });
            }
        }
    }

    private void hookToolboxCustomEditor(
            Class<?> mainClass,
            ClassLoader cl,
            Field kbCursorPosField,
            Method nativeReturn,
            Method nativeTypeChar
    ) {
        Class<?> customCls = tryLoad(cl, TB_CUSTOM_EDITOR);
        if (customCls == null) return;

        Field activityField = findField(customCls, "activity");
        Method onEditorAction = findMethod(customCls, "onEditorAction", int.class);
        if (onEditorAction != null && activityField != null) {
            hook(onEditorAction)
                    .setId("mc_tb_editor_action")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        int actionCode = (Integer) chain.getArg(0);
                        if ((actionCode & EditorInfo.IME_MASK_ACTION) == EditorInfo.IME_ACTION_NEXT) {
                            Object self = chain.getThisObject();
                            Object activity = activityField.get(self);
                            sendReturn(activity, nativeReturn, nativeTypeChar);
                            if (NativeBridge.isMultiLine() && self instanceof EditText) {
                                CaretMath.insertNewline((EditText) self);
                            }
                            return null;
                        }
                        return chain.proceed();
                    });
        }

        Method onSelChanged = findMethod(customCls, "onSelectionChanged", int.class, int.class);
        if (onSelChanged != null && activityField != null && kbCursorPosField != null) {
            hook(onSelChanged)
                    .setId("mc_tb_sel_changed")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        Object result = chain.proceed();
                        Object self = chain.getThisObject();
                        Object activity = activityField.get(self);
                        if (activity != null && self instanceof EditText) {
                            int selStart = (Integer) chain.getArg(0);
                            kbCursorPosField.setInt(activity, CaretMath.caretOffset(((EditText) self).getText(), selStart));
                        }
                        return result;
                    });
        }

        // Handle Enter and D-pad navigation on unpatched CustomEditText (e.g. --merge-toolbox APKs).
        Method tvOnKeyDown = findMethod(TextView.class, "onKeyDown", int.class, KeyEvent.class);
        if (tvOnKeyDown != null) {
            hook(tvOnKeyDown)
                    .setId("mc_tb_key_down")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        Object self = chain.getThisObject();
                        if (!customCls.isInstance(self)) return chain.proceed();
                        int keyCode = (Integer) chain.getArg(0);
                        EditText ed = (EditText) self;
                        if (keyCode == KeyEvent.KEYCODE_ENTER || keyCode == KeyEvent.KEYCODE_NUMPAD_ENTER) {
                            ed.onEditorAction(EditorInfo.IME_ACTION_NEXT);
                            return Boolean.TRUE;
                        }
                        if (keyCode == KeyEvent.KEYCODE_DPAD_LEFT) return CaretMath.moveHorizontal(ed, false);
                        if (keyCode == KeyEvent.KEYCODE_DPAD_RIGHT) return CaretMath.moveHorizontal(ed, true);
                        if (NativeBridge.isMultiLine() && keyCode == KeyEvent.KEYCODE_DPAD_UP) {
                            return CaretMath.moveVertical(ed, false);
                        }
                        if (NativeBridge.isMultiLine() && keyCode == KeyEvent.KEYCODE_DPAD_DOWN) {
                            return CaretMath.moveVertical(ed, true);
                        }
                        return chain.proceed();
                    });
        }

        Method tvOnKeyUp = findMethod(TextView.class, "onKeyUp", int.class, KeyEvent.class);
        if (tvOnKeyUp != null) {
            hook(tvOnKeyUp)
                    .setId("mc_tb_key_up")
                    .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                    .intercept(chain -> {
                        Object self = chain.getThisObject();
                        if (!customCls.isInstance(self)) return chain.proceed();
                        int keyCode = (Integer) chain.getArg(0);
                        if (keyCode == KeyEvent.KEYCODE_ENTER || keyCode == KeyEvent.KEYCODE_NUMPAD_ENTER
                                || keyCode == KeyEvent.KEYCODE_DPAD_LEFT || keyCode == KeyEvent.KEYCODE_DPAD_RIGHT
                                || (NativeBridge.isMultiLine() && (keyCode == KeyEvent.KEYCODE_DPAD_UP
                                || keyCode == KeyEvent.KEYCODE_DPAD_DOWN))) {
                            return Boolean.TRUE;
                        }
                        return chain.proceed();
                    });
        }

        // Guard against Mojang's trailing-'\n' nativeSetTextboxText bug in MainActivity$5$1.
        Class<?> watcherCls = tryLoad(cl, TB_TEXT_WATCHER);
        Field kbInputField = findField(mainClass, "keyboardInput");
        Method nativeSetText = findMethod(mainClass, "nativeSetTextboxText", String.class);
        if (watcherCls != null && kbInputField != null && nativeSetText != null) {
            Method onTextChanged = findMethod(watcherCls, "onTextChanged",
                    CharSequence.class, int.class, int.class, int.class);
            Field outer1Field = findField(watcherCls, "this$1");
            if (onTextChanged != null && outer1Field != null) {
                Field outer0Field = findField(outer1Field.getType(), "this$0");
                if (outer0Field != null) {
                    hook(onTextChanged)
                            .setId("mc_tb_text_changed")
                            .setExceptionMode(XposedInterface.ExceptionMode.PROTECTIVE)
                            .intercept(chain -> {
                                Object outer1 = outer1Field.get(chain.getThisObject());
                                Object activity = outer1 != null ? outer0Field.get(outer1) : null;
                                Object widget = activity != null ? kbInputField.get(activity) : null;
                                if (!(widget instanceof EditText)) return chain.proceed();
                                EditText ed = (EditText) widget;
                                Editable editable = ed.getText();
                                String text = editable != null ? editable.toString() : "";
                                int start = (Integer) chain.getArg(1);
                                int before = (Integer) chain.getArg(2);
                                int count = (Integer) chain.getArg(3);
                                String sanitized = CaretMath.sanitizeTrailingNewline(text, start, before, count, () -> {
                                    if (nativeTypeChar != null) {
                                        try {
                                            getInvoker(nativeTypeChar)
                                                    .setType(XposedInterface.Invoker.Type.ORIGIN)
                                                    .invoke(activity, "\b");
                                        } catch (Throwable ignored) {}
                                    }
                                });
                                if (sanitized == null) return null;
                                getInvoker(nativeSetText)
                                        .setType(XposedInterface.Invoker.Type.ORIGIN)
                                        .invoke(activity, sanitized);
                                return null;
                            });
                }
            }
        }
    }

    private void sendReturn(Object activity, Method nativeReturn, Method nativeTypeChar) {
        if (activity == null) return;
        try {
            if (nativeReturn != null) {
                getInvoker(nativeReturn)
                        .setType(XposedInterface.Invoker.Type.ORIGIN)
                        .invoke(activity);
            }
            if (!NativeBridge.isMultiLine() && nativeTypeChar != null) {
                getInvoker(nativeTypeChar)
                        .setType(XposedInterface.Invoker.Type.ORIGIN)
                        .invoke(activity, "\n");
            }
        } catch (Throwable t) {
            log(Log.WARN, TAG, "Failed to send return key to MCPE", t);
        }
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
