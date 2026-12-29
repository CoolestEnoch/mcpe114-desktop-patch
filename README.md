# mcpe114-desktop-patch

**English** | [简体中文](README.zh-CN.md)

Modern Android compatibility patches for **Minecraft PE 1.1.4.51** (and **Toolbox 4.3**), licensed under the **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)** (see [`LICENSE`](LICENSE)).

This repository provides two independent solutions:
1. **On-site APK patcher**: merges and patches your own APKs locally with freely composable options (`--toolbox`, `--desktop`, `--tb32`).
2. **Dual-API Xposed module (`com.mc114.fix`, Legacy Xposed API 82 + LSPosed API 102)**: a single APK supporting both older Android 5.0+ devices (classic Xposed / EdXposed / TaiChi) and the latest LSPosed without repacking the game. Automated builds are published directly to **GitHub Releases** via GitHub Actions.

## Compliance & Legal Disclaimer

- **Unofficial Product / Trademark Notice**: `NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.` Minecraft is a trademark of Mojang AB / Microsoft Corporation; Android is a trademark of Google LLC; Toolbox for Minecraft: PE is a trademark of its respective owner.
- **Compatibility-Only Scope (No Piracy / No DRM or License Bypass)**: This project only provides modern OS/hardware compatibility, desktop keyboard/mouse input, IME/CJK caret, and haptics fixes. It does **not** contain, enable, or assist with license verification, DRM, or signature-check bypass, paid feature cracking, or distribution of proprietary assets.
- **Legally Owned Backups Only**: This repository **does not include, host, or provide download links** for Minecraft PE or Toolbox. Use only **your own legally owned / legitimately purchased personal backups**.
- **Personal Use Only — Do Not Redistribute Patched APKs**: Locally patched APKs produced by `patcher/` combine proprietary third-party binaries with `GPL-3.0-or-later` code and are strictly for private personal use (permitted under GPL-3.0 Section 2 when not conveyed). Redistributing patched APKs violates both the original software's EULA/copyright and GPL-3.0.

## Tested Environments

- **ARM64-only on-site patcher (Throwback32)**: Nothing Phone (3a) (Android 16, ARM64-only)
- **Native ARM32 + Xposed module**: Xiaomi Pad 5 Pro (Android 13, LSPosed)

---

## Features

### 1. Game Fixes & Optimizations
- **Desktop keyboard/mouse & pointer capture**: moving the mouse or pressing `WASD` in-world enters keyboard/mouse mode and captures the pointer; touching the screen switches back to touch. Sums batched `AMotionEvent` historical deltas and feeds **1:1 raw relative counts** into the game (scaled by the in-game sensitivity slider). Supports scroll-wheel hotbar switching, menu/settings scrolling, and automatic pointer release on `onPause` / focus loss so the cursor does not get stuck.
- **Chat, sign, & CJK caret fixes**: fixes `WASD` becoming unresponsive after closing chat, single-line chat `Enter` failing to send, `Tab` / `Shift+Tab` completion and command history arrows, multi-line sign newlines/deletion and logical-line up/down navigation, and a hybrid caret offset calculation matching MCPE 1.1.4.51's renderer (UTF-8 bytes for preceding lines, Unicode codepoints for the current line).
- **Modern Android haptics**: fixes block-break vibration on Android 5–16 (API 33+ `VibrationAttributes`, API 26+ `VibrationEffect` + `AudioAttributes`, legacy fallback).
- **Low-latency touch & anti-rubber-banding**: preserves Android's VSYNC-aligned touch resampling/filtering so high-rate raw samples do not flood non-coalescing queues and snap the camera backward.

### 2. ARM32 Translator Integration (Throwback32)
- **ARM64-only device support**: bundles Throwback32 via `--tb32` so MCPE 1.1.4.51 (`armeabi-v7a`) runs directly on 64-bit-only Android 12+ devices.
- **Generalized widescreen, cutout, & cursor fixes**: computes aspect ratio from actual window bounds (`getMaximumWindowMetrics()` / `LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS`) without hardcoding specific aspect ratios, and passes a `null` surface to `createVirtualDisplay` so Android 16's `PointerChoreographer` does not hijack the mouse cursor viewport.
- **1:1 zero-copy touch fast path**: `GameWindow.touch` forwards `MotionEvent` directly when unscaled and unshifted, skipping extra copies and matrix transforms.

### 3. Toolbox 4.3 Integration
- **Single-APK merge**: merges Toolbox 4.3 into MCPE 1.1.4.51 via `--toolbox`, outputting a 4-byte-aligned **unsigned APK**. Freely composable with `--desktop` and `--tb32`.
- **`B` hotkey**: pressing `B` in-world opens the Toolbox menu and releases pointer capture (safely passes through untouched on vanilla MC without Toolbox).

### 4. Dual-API Xposed Module (`com.mc114.fix`)
- **Legacy & modern in one APK**: `minSdk 21`, with two strictly isolated entry classes—**API 102** (`ModernXposedEntry`) on modern LSPosed, and **Legacy API 82** (`LegacyXposedEntry`) on older phones / classic Xposed / EdXposed / TaiChi. Compiled with `-Xlint:deprecation -Werror` (zero deprecated API usage).
- **Self-contained native hook**: locates `libminecraftpe.so` / `libtbmenu.so` cross-namespace via `dl_iterate_phdr` and patches GOT/vtable slots directly (works inside standalone Toolbox's dynamic loader with zero `dlopen` namespace dependency). Does not hook `dispatchTouchEvent`, keeping touch overhead at zero.
- **Dynamic scope & target app verification**: `staticScope=false` for compatibility with renamed/side-by-side packages. Verifies the scoped app is actually Minecraft (`com.mojang.minecraftpe.MainActivity`, `NativeActivity` inheritance, and MCPE JNI method signatures) before loading `.so` or installing hooks—accidentally checking an unrelated app (such as a chat app) safely no-ops / `detach()`es. Native hooks resolve `libminecraftpe.so` symbols and relocations dynamically via `dl_iterate_phdr` without strict 1.1.4.51 offset rejection.

---

## On-Site Patching Guide (Arch Linux + `uv`)

### 1. Prepare Source APKs

Supply your own **legally owned / legitimately purchased personal backups** (tested on MCPE 1.1.4.51; MCPE uses dynamic ELF symbol resolution without strict hash rejection so other 1.1.x subversions can be attempted, while Toolbox 4.3 binary adapters remain version-specific):

| File | App & Version | `versionCode` | Notes |
| --- | --- | --- | --- |
| `MC.apk` | **Minecraft PE `1.1.4.51`** | `871010451` | `armeabi-v7a` |
| `Toolbox.apk` | **Toolbox for Minecraft: PE `4.3`** | `54` | package `io.mrarm.mctoolbox` |

Place them anywhere locally and pass their paths explicitly via `--mc` / `--toolbox` (and `--tb32` when bundling Throwback32). Renamed `MC.apk` / `Toolbox.apk` inputs are also accepted as long as internal class names and native libraries remain unmodified MCPE 1.1.4.51 / Toolbox 4.3 (outputs use the fixed package names listed in section 4).

### 2. Install Dependencies (Arch Linux)

Python is managed with `uv` (see `pyproject.toml`; no third-party Python packages are required):

```sh
# Official repositories
sudo pacman -S --needed uv curl clang lld llvm jdk-openjdk android-tools unzip

# AUR (apktool & Android SDK build-tools: aapt / aapt2 / zipalign / apksigner)
paru -S --needed android-apktool android-sdk-build-tools
```

> `jadx` and `ripgrep` are only needed for reverse engineering or debugging.

For building the **64-bit-only Throwback32 edition** (needs `android.jar` and `d8`), install Android SDK Platform 36 and build-tools 36.0.0, e.g. under `~/Android/android-sdk`:

```sh
export ANDROID_HOME="$HOME/Android/android-sdk"
mkdir -p "$ANDROID_HOME"
sdkmanager --sdk_root="$ANDROID_HOME" "platforms;android-36" "build-tools;36.0.0"
```

Alternatively, install `android-platform` from the AUR and point `ANDROID_HOME` to it.

### 3. Prepare Throwback32 (for 64-bit-only builds)

Pass a Throwback32 APK explicitly via `--tb32 /path/to/armbat.apk` (alias `--armbat`). Both the upstream release and self-built APKs are supported:

- **Upstream release**: download `armbat-0.1.8-9.apk` from [Throwback32 v0.1.8](https://github.com/Khang5687/throwback32/releases/tag/v0.1.8).
- **Source repository**: [Khang5687/throwback32](https://github.com/Khang5687/throwback32)

### 4. Run the Patcher

Features are enabled automatically based on the arguments you pass (combine freely; at least one of `--toolbox`, `--desktop`, or `--tb32` is required):

| Argument | Description |
| --- | --- |
| `--mc <path>` | MCPE 1.1.4.51 APK (required) |
| `--toolbox <path>` | Merge Toolbox 4.3 from this APK |
| `--tb32 <path>` | Bundle Throwback32 from this APK (alias `--armbat`) |
| `--desktop` | Apply desktop KB/M, pointer capture, IME, and CJK caret patches |

Examples:

```sh
# 1. Full build (Toolbox + desktop fixes + Throwback32)
uv run patcher/patch.py --mc MC.apk --toolbox Toolbox.apk --tb32 armbat.apk --desktop

# 2. Vanilla MC with desktop fixes only
uv run patcher/patch.py --mc MC.apk --desktop

# 3. Merge MC + Toolbox only (for use with the Xposed module on ARM32)
uv run patcher/patch.py --mc MC.apk --toolbox Toolbox.apk
```

Outputs (**all outputs are 4-byte-aligned unsigned APKs; no signing keys or auto-signing are provided**):

| Output File | Package Name | Description |
| --- | --- | --- |
| `Minecraft-1.1.4.51-Toolbox-4.3-armv7-unsigned.apk` | `local.mcpe114.toolbox` | Toolbox-merged ARMv7 APK (`--toolbox`) |
| `Minecraft-1.1.4.51-Toolbox-4.3-Throwback32-unsigned.apk` | `local.mcpe114.tb32box` | Toolbox + Throwback32 dual-ABI APK (`--toolbox --tb32`) |
| `Minecraft-1.1.4.51-armv7-unsigned.apk` | `local.mcpe114.vanilla` | Vanilla ARMv7 APK (no `--toolbox`) |
| `Minecraft-1.1.4.51-Throwback32-unsigned.apk` | `local.mcpe114.tb32` | Vanilla + Throwback32 dual-ABI APK (`--tb32`, no `--toolbox`) |

### 5. Controls Reference (with `--desktop`)

- **Look & move**: move the mouse or press `WASD` in-world to enter keyboard/mouse mode and capture the pointer; touch the screen to switch back to touch.
- **Toolbox menu**: press `B` in-world to open Toolbox (releases pointer); press `Esc` to return.
- **Scroll wheel**: cycles hotbar slots in-world; scrolls hovered lists in menus/settings.
- **Chat**: `Tab` / `Shift+Tab` completion, Up/Down command history, `Enter` to send; `WASD` resumes immediately after closing.
- **Signs & CJK caret**: multi-line `Enter` newlines, end-of-line deletion, logical-line Up/Down movement, and accurate mixed CJK/ASCII caret positioning.

---

## Xposed Module (Dual-API: Legacy 82 + LSPosed 102, `com.mc114.fix`)

For **native ARM32 (`armeabi-v7a`)** phones running **Android 5.0+**: a single APK adapts automatically—modern LSPosed reads `META-INF/xposed/module.prop` and loads `ModernXposedEntry` (API 102), while legacy frameworks read `AndroidManifest.xml` and `assets/xposed_init` and load `LegacyXposedEntry` (API 82). The two entries are strictly isolated and never conflict.

> **Scope boundary**: This Xposed module targets **native ARM32 processes only**. It **does not** perform 32-bit → 64-bit translation and cannot hook games running inside Throwback32 on ARM64-only phones (a 64-bit host process cannot load an `armeabi-v7a` `.so`, and `libminecraftpe.so` lives inside Dynarmic's guest arena). On ARM64-only devices, use the on-site patcher above with both `--tb32` and `--desktop`.

1. Download the unsigned `MCPE-1.1.4.51-Desktop-Xposed-unsigned.apk` (and `SHA256SUMS.txt`) from **GitHub Releases**, **sign it yourself**, and install it.
2. Enable **`com.mc114.fix`** in your Xposed / LSPosed manager and select your target package (uses **dynamic scope**, `staticScope=false`):
   - Default recommended scope: `com.mojang.minecraftpe`, `com.mojang.minecraftpe114`, `io.mrarm.mctoolbox`, `local.mcpe114.toolbox` (when launching MC via standalone Toolbox, MC runs inside `io.mrarm.mctoolbox`, so check Toolbox).
   - **Side-by-side / renamed packages**: we do not enumerate custom package names—**simply check your renamed MC or Toolbox package manually in scope even if LSPosed does not mark it as a recommended app** (useful for side-by-side coexistence with newer Minecraft versions). Both are detected and verified by internal class names and `libminecraftpe.so` signatures.
3. Force-stop and relaunch the game. When Toolbox's `libtbmenu.so` is loaded, the `B` hotkey is enabled automatically.

### GitHub Actions Release Workflow

`.github/workflows/release-xposed.yml` **builds only the unsigned Xposed module** (never runs `patcher/`) and uploads directly to **GitHub Releases** (no Actions Artifacts, no signing):

- Tag push: `git tag v1.0.0 && git push origin v1.0.0`
- Manual dispatch: run `Release Xposed Module` in GitHub Actions (default tag: `xposed-latest`)

---

## License

Licensed under **GPL-3.0-or-later** (see [`LICENSE`](LICENSE)). Third-party component licenses and trademark notices are listed in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md), and verbatim upstream [Throwback32](https://github.com/Khang5687/throwback32) notices are preserved in [`patcher/notices/throwback32/`](patcher/notices/throwback32/).
