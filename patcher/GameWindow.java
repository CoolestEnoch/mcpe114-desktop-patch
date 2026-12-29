// SPDX-License-Identifier: GPL-3.0-or-later
package local.mcpe;

import android.app.Activity;
import android.content.Context;
import android.graphics.Matrix;
import android.graphics.Rect;
import android.os.Build;
import android.util.DisplayMetrics;
import android.util.Log;
import android.util.SparseArray;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.widget.FrameLayout;

/** The real window hosting the translated MCPE NativeActivity. */
public final class GameWindow {
    public interface Queue {
        boolean key(KeyEvent event);
        boolean touch(MotionEvent event);
    }

    private static volatile GameWindow active;

    private final Activity host;
    private final FrameLayout frame;
    private final Queue queue;
    private final SparseArray<KeyEvent> held = new SparseArray<>();
    private final Matrix touchMatrix = new Matrix();
    private final int[] origin = new int[2];
    private boolean wantCapture, keySeen, mouseSeen, relativeSeen, touchForwarding;

    private GameWindow(FrameLayout frame, Queue queue) {
        this.host = (Activity) frame.getContext();
        this.frame = frame;
        this.queue = queue;
        active = this;
        // ViewRootImpl sends captured events down the focused view's branch.
        // The guest's SurfaceView does not take focus by itself.
        frame.setFocusableInTouchMode(true);
        if (Build.VERSION.SDK_INT >= 26) {
            frame.setOnCapturedPointerListener((v, ev) -> mouse(ev, true));
        }
        if (frame.findFocus() == null) frame.requestFocus();
    }

    public static GameWindow attach(FrameLayout frame, Activity guest, Queue queue) {
        if (!guest.getClass().getName().equals("com.mojang.minecraftpe.MainActivity")) return null;
        return new GameWindow(frame, queue);
    }

    public boolean setCapture(boolean enable) {
        wantCapture = enable;
        if (Build.VERSION.SDK_INT >= 26) {
            if (enable) {
                keySeen = false;
                View cur = frame.findFocus();
                if (cur != null && cur.onCheckIsTextEditor()) cur.clearFocus();
                frame.setFocusableInTouchMode(true);
                frame.requestFocus();
                InputMethodManager imm = (InputMethodManager) host.getSystemService(Context.INPUT_METHOD_SERVICE);
                if (imm != null) {
                    imm.hideSoftInputFromWindow(frame.getWindowToken(), 0);
                    imm.restartInput(frame);
                }
                frame.requestPointerCapture();
                Log.i("MCWindow", "Pointer capture requested (windowFocus=" +
                        frame.hasWindowFocus() + ", focused=" + frame.isFocused() + ")");
            } else {
                frame.releasePointerCapture();
            }
        }
        return true;
    }

    public static boolean setCapture(Activity host, boolean enable) {
        GameWindow w = active;
        if (w == null || w.host != host) return false;
        return w.setCapture(enable);
    }

    // Called only for the Throwback32 host (Android 12+). Hide system bars
    // before sizing the guest, including on phones with landscape cutouts.
    public static void fullscreen(Activity host) {
        Window w = host.getWindow();
        if (w == null) return;
        WindowManager.LayoutParams params = w.getAttributes();
        if (Build.VERSION.SDK_INT >= 30) {
            params.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS;
            w.setDecorFitsSystemWindows(false);
        } else if (Build.VERSION.SDK_INT >= 28) {
            params.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        }
        w.setAttributes(params);
        w.setStatusBarColor(0);
        w.setNavigationBarColor(0);
        applyImmersive(w.getDecorView());
        w.getDecorView().post(() -> applyImmersive(w.getDecorView()));
    }

    private static void applyImmersive(View decor) {
        if (decor == null || Build.VERSION.SDK_INT < 30) return;
        WindowInsetsController bars = decor.getWindowInsetsController();
        if (bars != null) {
            bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            bars.hide(WindowInsets.Type.systemBars());
        }
    }

    public static DisplayMetrics panel(Activity host) {
        DisplayMetrics metrics = new DisplayMetrics();
        metrics.setTo(host.getResources().getDisplayMetrics());
        WindowManager manager = host.getWindowManager();
        if (manager != null && Build.VERSION.SDK_INT >= 30) {
            Rect bounds = host.isInMultiWindowMode()
                    ? manager.getCurrentWindowMetrics().getBounds()
                    : manager.getMaximumWindowMetrics().getBounds();
            if (bounds.width() > 0 && bounds.height() > 0) {
                metrics.widthPixels = bounds.width();
                metrics.heightPixels = bounds.height();
            }
        }
        Log.i("MCWindow", "Game window " + metrics.widthPixels + "x" + metrics.heightPixels);
        return metrics;
    }

    public boolean preImeKey(KeyEvent event) {
        if (!frame.isShown()) return false;
        View target = frame.findFocus();
        if (!wantCapture && target != null && target.onCheckIsTextEditor()) return false;
        return key(event);
    }

    public boolean key(KeyEvent event) {
        int code = event.getKeyCode();
        int action = event.getAction();
        if (!frame.isShown() || action == KeyEvent.ACTION_MULTIPLE ||
                code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_VOLUME_UP ||
                code == KeyEvent.KEYCODE_VOLUME_DOWN || code == KeyEvent.KEYCODE_VOLUME_MUTE ||
                code == KeyEvent.KEYCODE_POWER || code == KeyEvent.KEYCODE_HOME ||
                KeyEvent.isMediaSessionKey(code)) return false;
        // Let the focused editor handle composition, typing, deletion and Enter
        // (CustomEditText.onEditorAction sends chat and inserts '\n' in signs).
        // Escape belongs to the game, even when chat or sign editing is open.
        View target = frame.findFocus();
        boolean isEditor = target != null && target.onCheckIsTextEditor();
        boolean multiLine = isEditor && Boolean.TRUE.equals(target.getTag());
        boolean toGame = code == KeyEvent.KEYCODE_ESCAPE ||
                code == KeyEvent.KEYCODE_TAB ||
                (!multiLine && (code == KeyEvent.KEYCODE_DPAD_UP || code == KeyEvent.KEYCODE_DPAD_DOWN));
        if (!wantCapture && action == KeyEvent.ACTION_DOWN &&
                (code == KeyEvent.KEYCODE_DPAD_UP || code == KeyEvent.KEYCODE_DPAD_DOWN ||
                 code == KeyEvent.KEYCODE_DPAD_LEFT || code == KeyEvent.KEYCODE_DPAD_RIGHT ||
                 code == KeyEvent.KEYCODE_TAB || code == KeyEvent.KEYCODE_DEL ||
                 code == KeyEvent.KEYCODE_FORWARD_DEL || code == KeyEvent.KEYCODE_ENTER ||
                 code == KeyEvent.KEYCODE_NUMPAD_ENTER)) {
            Log.d("MCWindow", "editKey code=" + code + " ed=" + isEditor + " ml=" + multiLine + " toGame=" + toGame);
        }
        if (!wantCapture && isEditor && held.get(code) == null && !toGame) return false;
        if (!queue.key(new KeyEvent(event))) return false;
        if (action == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0)
            held.put(code, new KeyEvent(event));
        if (action == KeyEvent.ACTION_UP) held.remove(code);
        if (!keySeen) {
            Log.i("MCWindow", "Keyboard forwarded to game (code=" + code + " act=" + action + ")");
            keySeen = true;
        }
        return true;
    }

    public void pause() {
        touchForwarding = false;
        for (int i = 0; i < held.size(); i++)
            queue.key(KeyEvent.changeAction(held.valueAt(i), KeyEvent.ACTION_UP));
        held.clear();
        if (Build.VERSION.SDK_INT >= 26) {
            frame.releasePointerCapture();
        }
        View cur = frame.findFocus();
        if (cur != null) cur.clearFocus();
        frame.clearFocus();
    }

    public void lostFocus() {
        windowFocusChanged(false);
    }

    public void windowFocusChanged(boolean hasFocus) {
        if (!hasFocus) {
            touchForwarding = false;
            for (int i = 0; i < held.size(); i++)
                queue.key(KeyEvent.changeAction(held.valueAt(i), KeyEvent.ACTION_UP));
            held.clear();
            if (Build.VERSION.SDK_INT >= 26) {
                frame.releasePointerCapture();
            }
            return;
        }
        fullscreen(host);
        View target = frame.findFocus();
        if (target == null || !target.onCheckIsTextEditor()) {
            frame.requestFocus();
        }
        if (wantCapture && Build.VERSION.SDK_INT >= 26 && !frame.hasPointerCapture()) {
            frame.requestPointerCapture();
        }
    }

    public boolean mouse(MotionEvent event, boolean captured) {
        if (!frame.isShown() || frame.getChildCount() == 0) return false;
        boolean isMouse = event.isFromSource(InputDevice.SOURCE_MOUSE) ||
                event.isFromSource(InputDevice.SOURCE_MOUSE_RELATIVE) ||
                (event.getPointerCount() > 0 && event.getToolType(0) == MotionEvent.TOOL_TYPE_MOUSE);
        if (!captured && !isMouse) {
            if (event.isFromSource(InputDevice.SOURCE_TOUCHSCREEN)) return touch(event);
            return false;
        }
        View child = frame.getChildAt(0);
        // The activity receives coordinates in the window, while captured
        // movement is already relative and must never be translated.
        frame.getLocationInWindow(origin);
        MotionEvent copy = Embedded.transform(event, child.getScaleX(), child.getScaleY(),
                origin[0] + child.getX(), origin[1] + child.getY(), captured);
        try {
            boolean accepted = queue.touch(copy);
            if (accepted && (captured ? !relativeSeen : !mouseSeen)) {
                Log.i("MCWindow", captured ? "Captured mouse forwarded" : "Menu mouse forwarded");
                if (captured) relativeSeen = true;
                else mouseSeen = true;
            }
            return accepted;
        } finally {
            copy.recycle();
        }
    }

    private boolean touch(MotionEvent event) {
        View child = frame.getChildAt(0);
        float scaleX = child.getScaleX();
        float scaleY = child.getScaleY();
        if (scaleX <= 0f || scaleY <= 0f) return false;

        frame.getLocationInWindow(origin);
        float ox = origin[0] + child.getX();
        float oy = origin[1] + child.getY();
        int action = event.getActionMasked();

        if (action == MotionEvent.ACTION_DOWN) {
            touchForwarding = false;
            float lx = (event.getX() - ox) / scaleX;
            float ly = (event.getY() - oy) / scaleY;
            if (lx < 0f || ly < 0f || lx >= child.getWidth() || ly >= child.getHeight()) {
                return false;
            }
        } else if (!touchForwarding) {
            return false;
        }

        boolean accepted;
        if (Math.abs(scaleX - 1f) < 1e-4f && Math.abs(scaleY - 1f) < 1e-4f &&
                Math.abs(ox) < 0.5f && Math.abs(oy) < 0.5f) {
            accepted = queue.touch(event);
        } else {
            MotionEvent copy = MotionEvent.obtain(event);
            try {
                touchMatrix.setScale(1f / scaleX, 1f / scaleY);
                touchMatrix.postTranslate(-ox / scaleX, -oy / scaleY);
                copy.transform(touchMatrix);
                accepted = queue.touch(copy);
            } finally {
                copy.recycle();
            }
        }
        touchForwarding = accepted && action != MotionEvent.ACTION_UP && action != MotionEvent.ACTION_CANCEL;
        return accepted;
    }
}
