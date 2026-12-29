// SPDX-License-Identifier: GPL-3.0-or-later
package local.mcpe;

import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.os.*;
import android.util.Log;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.Arrays;

/** Fixed, in-package game entry. No import intents or arbitrary APK paths. */
public final class Embedded extends Activity {
    private static Context app;
    private static boolean useGuest;
    private static final String WRITE = android.Manifest.permission.WRITE_EXTERNAL_STORAGE;
    static boolean translate(String[] abis) {
        java.util.List<String> cpu = Arrays.asList(abis);
        return cpu.contains("arm64-v8a") && !cpu.contains("armeabi-v7a") &&
               !cpu.contains("armeabi") && !cpu.contains("x86") && !cpu.contains("x86_64");
    }
    public static boolean initialize(Context context) {
        app = context;
        // Capture the host ABIs before GuestLauncher presents a virtual ARMv7 device.
        useGuest = translate(Build.SUPPORTED_ABIS);
        Log.i("MCEntry", Arrays.toString(Build.SUPPORTED_ABIS) + " Throwback32=" + useGuest);
        return useGuest && Build.VERSION.SDK_INT >= 31;
    }
    public static Context hostContext() {
        return app;
    }
    public static File storage() {
        return Environment.getExternalStorageDirectory();
    }
    public static boolean storageAllowed() {
        return app.checkSelfPermission(WRITE) == PackageManager.PERMISSION_GRANTED;
    }
    public static File privateData() {
        return new File(app.getFilesDir(), "translated");
    }
    public static String archive() {
        return new File(app.getFilesDir(), "embedded/game.apk").getAbsolutePath();
    }
    private void failure(String message) {
        if (!isFinishing()) new AlertDialog.Builder(this).setMessage(message)
            .setPositiveButton(android.R.string.ok, (d, i) -> finish()).setOnCancelListener(d -> finish()).show();
    }
    private void start(String name) {
        startActivity(new Intent().setClassName(this, name));
        finish();
    }
    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (!useGuest) {
            if (Build.VERSION.SDK_INT >= 23 && android.os.Process.is64Bit()) {
                failure("This device did not select a 32-bit process. Install the ARMv7 APK instead.");
                return;
            }
            start("com.mojang.minecraftpe.MainActivity");
            return;
        }
        if (Build.VERSION.SDK_INT < 31) {
            failure("Throwback32 requires Android 12 or later.");
            return;
        }
        if (!storageAllowed() && !getPreferences(0).getBoolean("asked",false)) {
            getPreferences(0).edit().putBoolean("asked",true).apply();
            requestPermissions(new String[]{WRITE}, 18);
        } else prepare();
    }
    @Override public void onRequestPermissionsResult(int code, String[] names, int[] grants) {
        super.onRequestPermissionsResult(code,names,grants);
        if (code==18) prepare();
    }
    private void prepare() {
        setContentView(new ProgressBar(this));
        new Thread(() -> {
            try {
                File guest = new File(archive());
                File dir = guest.getParentFile();
                dir.mkdirs();
                long version = getPackageManager().getPackageInfo(getPackageName(),0).lastUpdateTime;
                if (!guest.isFile() || getPreferences(0).getLong("updated",-1) != version) {
                    File temp = File.createTempFile("game-", ".apk", dir);
                    try {
                        try (InputStream in = getAssets().open("embedded/game.apk");
                             OutputStream out = new FileOutputStream(temp)) {
                            byte[] buf = new byte[131072];
                            for (int n; (n = in.read(buf)) != -1;) out.write(buf,0,n);
                        }
                        if (!temp.setReadOnly() || !temp.renameTo(guest))
                            throw new IOException("Could not install the private game archive");
                        getPreferences(0).edit().putLong("updated",version).apply();
                    } finally { temp.delete(); }
                }
                runOnUiThread(() -> { if (!isDestroyed()) start("dev.armbat.MainActivity"); });
            } catch (Exception e) {
                Log.e("MCEntry","Game preparation failed",e);
                runOnUiThread(() -> failure(e.toString()));
            }
        }, "MC assets").start();
    }
    public static void result(Activity host, Object error) {
        if (error != null && !host.isFinishing()) {
            Log.e("MCEntry", error.toString());
            new AlertDialog.Builder(host).setMessage(error.toString())
                .setPositiveButton(android.R.string.ok,(d,i)->host.finish())
                .setOnCancelListener(d->host.finish()).show();
        }
    }
    public static MotionEvent transform(MotionEvent event, float scale, float sx, float sy) {
        return transform(event, scale, scale, sx, sy, false);
    }
    public static MotionEvent transform(MotionEvent event, float scaleX, float scaleY,
                                        float sx, float sy, boolean captured) {
        MotionEvent copy;
        if (captured || event.isFromSource(InputDevice.SOURCE_MOUSE_RELATIVE)) {
            copy = relativeMotion(event);
        } else {
            copy = MotionEvent.obtain(event);
            if (scaleX > 0 && scaleY > 0)
                copy.setLocation((event.getX()-sx)/scaleX,(event.getY()-sy)/scaleY);
        }
        if (event.getActionMasked()==MotionEvent.ACTION_SCROLL) {
            // The runtime forwards edge flags but drops AXIS_VSCROLL. Keep
            // the pointer coordinates intact for scrolling the hovered list.
            int wheel = Math.round(event.getAxisValue(MotionEvent.AXIS_VSCROLL) * 256f);
            copy.setEdgeFlags(0x4d430000 | (Math.max(-32768, Math.min(32767, wheel)) & 0xffff));
        }
        return copy;
    }

    private static MotionEvent relativeMotion(MotionEvent event) {
        if (event.getHistorySize() == 0 && event.isFromSource(InputDevice.SOURCE_MOUSE_RELATIVE))
            return MotionEvent.obtain(event);
        // Relative sources ignore setLocation. Build a new sample because
        // Throwback32 reads only the last coordinate pair in a batch.
        boolean trackpad = event.isFromSource(InputDevice.SOURCE_TOUCHPAD);
        int ax = trackpad ? MotionEvent.AXIS_RELATIVE_X : MotionEvent.AXIS_X;
        int ay = trackpad ? MotionEvent.AXIS_RELATIVE_Y : MotionEvent.AXIS_Y;
        MotionEvent.PointerProperties prop = new MotionEvent.PointerProperties();
        MotionEvent.PointerCoords point = new MotionEvent.PointerCoords();
        event.getPointerProperties(0, prop);
        event.getPointerCoords(0, point);
        point.x = event.getAxisValue(ax);
        point.y = event.getAxisValue(ay);
        for (int i = 0; i < event.getHistorySize(); i++) {
            point.x += event.getHistoricalAxisValue(ax, i);
            point.y += event.getHistoricalAxisValue(ay, i);
        }
        return MotionEvent.obtain(event.getDownTime(), event.getEventTime(), event.getActionMasked(), 1,
                new MotionEvent.PointerProperties[]{prop}, new MotionEvent.PointerCoords[]{point},
                event.getMetaState(), event.getButtonState(), event.getXPrecision(), event.getYPrecision(),
                event.getDeviceId(), event.getEdgeFlags(), InputDevice.SOURCE_MOUSE_RELATIVE, event.getFlags());
    }
}
