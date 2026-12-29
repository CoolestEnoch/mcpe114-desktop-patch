// SPDX-License-Identifier: GPL-3.0-or-later
package com.mc114.fix;

import android.app.Activity;
import android.content.Context;
import android.media.AudioAttributes;
import android.os.Build;
import android.os.VibrationAttributes;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.util.Log;

/** Modern Android 8-16 haptics helper for MCPE 1.1.4.51. */
final class HapticsHelper {
    private static final String TAG = "MCHapticsXposed";
    private static final int MIN_PULSE_MS = 35;
    private static final int USAGE_MEDIA = 19;

    private HapticsHelper() {}

    @SuppressWarnings("deprecation")
    static void pulse(Activity activity, int durationMs) {
        if (activity == null || durationMs <= 0) return;
        try {
            Context ctx = activity.getParent() != null ? activity.getParent() : activity;
            Vibrator vibrator = null;
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                VibratorManager vm = (VibratorManager) ctx.getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
                if (vm != null) vibrator = vm.getDefaultVibrator();
            }
            if (vibrator == null) {
                vibrator = (Vibrator) ctx.getSystemService(Context.VIBRATOR_SERVICE);
            }
            if (vibrator == null || !vibrator.hasVibrator()) return;

            long ms = Math.max(MIN_PULSE_MS, durationMs);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                VibrationEffect effect = VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE);
                VibrationAttributes attrs = VibrationAttributes.createForUsage(USAGE_MEDIA);
                vibrator.vibrate(effect, attrs);
            } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                VibrationEffect effect = VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE);
                AudioAttributes attrs = new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_GAME)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build();
                vibrator.vibrate(effect, attrs);
            } else {
                vibrator.vibrate(ms);
            }
        } catch (Throwable t) {
            Log.w(TAG, "Vibration request failed", t);
        }
    }
}
