# Third-Party Notices

This repository's original source code and scripts are licensed under the **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)**. See [`LICENSE`](LICENSE) for the full license text.

## Third-Party Open-Source Components

### Throwback32 (and bundled components)
- **Source**: <https://github.com/Khang5687/throwback32> (v0.1.8)
- **License**: `GPL-3.0-or-later` (combined work)
- **Usage**: Optional runtime APK supplied locally by the user via `--tb32` / `--armbat` when running `patcher/patch.py`. Verbatim upstream license texts and notices are preserved in [`patcher/notices/throwback32/`](patcher/notices/throwback32/).
- **Components documented in upstream `NOTICE` / `LICENSING.md`**:
  - **armbat** (by dima-xd) — `Apache-2.0`
  - **Dynarmic** (dima-xd fork, original code) — `0BSD`
  - **{fmt}, mcl, oaknut, robin-map** (Dynarmic externals) — `MIT`
  - **LZ4 1.10.0** — `BSD-2-Clause`
  - **smali / dexlib2** — `BSD-3-Clause`
  - **AOSP bionic guest sysroot, Kotlin stdlib, AndroidX / Jetpack Compose, Guava, Roboto** — `Apache-2.0`
  - **ICU 76.1** — `Unicode-3.0`
  - **Boost** (source tree only, not compiled into APK) — `BSL-1.0`

### Legacy Xposed API 82
- **Artifact**: `de.robv.android.xposed:api:82`
- **License**: `Apache-2.0`
- **Usage**: Compile-only dependency used to build `LegacyXposedEntry.java` in the Xposed module (`com.mc114.fix`).

### libxposed API 102
- **Artifact**: `io.github.libxposed:api:102.0.0`
- **License**: `Apache-2.0`
- **Usage**: Compile-only dependency used to build `ModernXposedEntry.java` in the Xposed module (`com.mc114.fix`).

## Trademark Notice

**Minecraft** is a trademark of **Mojang AB** / **Microsoft Corporation**. **Android** is a trademark of **Google LLC**. **Toolbox for Minecraft: PE** is a trademark of its respective owner.

This project is an unofficial compatibility tool:

> NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.
