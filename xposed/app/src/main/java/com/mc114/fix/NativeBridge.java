// SPDX-License-Identifier: GPL-3.0-or-later
package com.mc114.fix;

import android.app.Activity;
import android.content.Context;
import android.os.Build;
import android.util.Log;
import android.view.View;
import android.view.Window;
import android.view.inputmethod.InputMethodManager;

import java.io.File;
import java.lang.ref.WeakReference;
import java.lang.reflect.Method;

/** JNI bridge between libmcpe_desktop.so and the Java Xposed hooks. */
public final class NativeBridge {
    private static final String TAG = "MCDesktopBridge";
    private static final String SO_NAME = "libmcpe_desktop.so";

    private static volatile WeakReference<Activity> activeActivity = new WeakReference<>(null);
    private static volatile boolean captureRequested;
    private static volatile boolean multiLine;
    private static volatile Method hideKeyboardMethod;
    private static volatile boolean initialized;

    private NativeBridge() {}

    private static native void nativeRegisterBridge();
    private static native boolean nativeTryHook();
    static native boolean nativeIsCaptureRequested();
    static native boolean nativeIsMultiLine();

    static synchronized void init(String modulePath) {
        if (initialized) return;
        try {
            loadNativeLibrary(modulePath);
            nativeRegisterBridge();
            initialized = true;
            boolean hooked = nativeTryHook();
            Log.i(TAG, "NativeBridge initialized (hooked=" + hooked + ")");
        } catch (Throwable t) {
            Log.w(TAG, "Failed to register NativeBridge", t);
        }
    }

    private static void loadNativeLibrary(String modulePath) {
        if (modulePath != null && !modulePath.isEmpty()) {
            File parent = new File(modulePath).getParentFile();
            if (parent != null) {
                File[] candidates = {
                        new File(parent, "lib/arm/" + SO_NAME),
                        new File(parent, "lib/armeabi-v7a/" + SO_NAME),
                };
                for (File f : candidates) {
                    if (f.isFile()) {
                        try {
                            System.load(f.getAbsolutePath());
                            return;
                        } catch (Throwable ignored) {}
                    }
                }
            }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                try {
                    System.load(modulePath + "!/lib/armeabi-v7a/" + SO_NAME);
                    return;
                } catch (Throwable ignored) {}
            }
        }
        System.loadLibrary("mcpe_desktop");
    }

    static void tryHookNative() {
        if (!initialized) return;
        try {
            nativeTryHook();
        } catch (Throwable t) {
            Log.w(TAG, "nativeTryHook failed", t);
        }
    }

    static void setActivity(Activity activity, Method hideKeyboard) {
        activeActivity = new WeakReference<>(activity);
        hideKeyboardMethod = hideKeyboard;
    }

    static boolean isMultiLine() {
        return multiLine;
    }

    static boolean isCaptureRequested() {
        return captureRequested;
    }

    /** Called from libmcpe_desktop.so when mouse capture should change. */
    public static void onCaptureRequest(final boolean enable) {
        captureRequested = enable;
        final Activity activity = activeActivity.get();
        if (activity == null) {
            Log.w(TAG, "onCaptureRequest(" + enable + ") ignored: activeActivity is null");
            return;
        }
        activity.runOnUiThread(() -> applyCapture(activity, enable));
    }

    /** Called from libmcpe_desktop.so when showKeyboard/hideKeyboard fires. */
    public static void onMultiLineChanged(final boolean ml) {
        multiLine = ml;
    }

    static void releaseCapture(Activity activity) {
        if (activity == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        Window window = activity.getWindow();
        if (window == null) return;
        View decor = window.getDecorView();
        if (decor != null) decor.releasePointerCapture();
    }

    static void onWindowFocusGained(Activity activity) {
        if (!captureRequested || activity == null || Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        Window window = activity.getWindow();
        if (window == null) return;
        View decor = window.getDecorView();
        if (decor == null) return;
        View focused = decor.findFocus();
        if (focused == null || !focused.onCheckIsTextEditor()) {
            decor.setFocusableInTouchMode(true);
            decor.requestFocus();
            if (!decor.hasPointerCapture()) decor.requestPointerCapture();
        }
    }

    private static void applyCapture(Activity activity, boolean enable) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        Window window = activity.getWindow();
        if (window == null) return;
        View decor = window.getDecorView();
        if (decor == null) return;

        if (enable) {
            Method hide = hideKeyboardMethod;
            if (hide != null) {
                try {
                    hide.invoke(activity);
                } catch (Throwable ignored) {}
            }
            View focused = decor.findFocus();
            if (focused != null && focused.onCheckIsTextEditor()) {
                focused.clearFocus();
            }
            decor.setFocusableInTouchMode(true);
            decor.requestFocus();
            InputMethodManager imm = (InputMethodManager) activity.getSystemService(Context.INPUT_METHOD_SERVICE);
            if (imm != null) {
                imm.hideSoftInputFromWindow(decor.getWindowToken(), 0);
            }
            decor.requestPointerCapture();
            Log.i(TAG, "Pointer capture requested (windowFocus=" +
                    decor.hasWindowFocus() + ", focused=" + decor.isFocused() + ")");
        } else {
            decor.releasePointerCapture();
            Log.i(TAG, "Pointer capture released");
        }
    }
}
