# mcpe114-desktop-patch

[English](README.md) | **简体中文**

为 **Minecraft PE 1.1.4.51**（及 **Toolbox 4.3**）提供现代 Android 适配补丁，基于 **GNU General Public License v3.0 or later (`GPL-3.0-or-later`)** 开源（见 [`LICENSE`](LICENSE)）。

本项目提供两套独立方案：
1. **现场修补脚本**：在本地把你自备的原始 APK 合并并打补丁，支持通过可叠加开关自由组合 **整合 Toolbox**、**修补键鼠**、**整合 Throwback32（64-bit-only 手机支持）**。
2. **Xposed 模块（双 API：Legacy Xposed API 82 + LSPosed API 102，包名 `com.mc114.fix`）**：单 APK 同时支持老手机（Android 5.0+ 经典 Xposed / EdXposed / 太极）与最新 LSPosed，无需重打包 APK；构建结果通过 GitHub Actions 直接发布到 **GitHub Releases**。

## 合规与免责声明

- **非官方声明 / 商标说明**：`NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.`（非 Minecraft 官方产品，未获 Mojang 或 Microsoft 批准或关联。）Minecraft 是 Mojang AB / Microsoft Corporation 的商标，Android 是 Google LLC 的商标，Toolbox for Minecraft: PE 是其各自所有者的商标。
- **仅限兼容性修复（无盗版 / 无 DRM 或校验绕过）**：本项目仅提供现代操作系统/硬件兼容性、桌面键鼠输入、输入法与中文光标以及震动适配修复；**不包含、不启用、也不协助**任何许可证校验、DRM 或签名校验绕过、付费内容破解或专有资源分发。
- **仅限本人合法拥有并自行备份的正版 APK**：本仓库**不包含、不提供、也不附带任何 Minecraft PE 或 Toolbox 的下载链接与分发渠道**。请使用您本人合法拥有并自行备份的正版原始 APK。
- **仅限个人自用，严禁二次分发修补后的 APK**：`patcher/` 在本地生成的修补 APK 将第三方专有二进制文件与 `GPL-3.0-or-later` 代码组合在一起，仅限私人自用（依据 GPL-3.0 第 2 条，不向外传播时允许）。二次分发修补后的 APK 会同时违反原软件的最终用户许可协议/著作权以及 GPL-3.0。

## 已测试环境

- **纯 ARM64 现场修补（Throwback32）**：Nothing Phone (3a)（Android 16，纯 64 位）
- **原生 ARM32 + Xposed 模块**：Xiaomi Pad 5 Pro（Android 13，LSPosed）

---

## 特性

### 1. 游戏修复与优化
- **桌面级键鼠与指针捕获**：进入世界后移动鼠标或按 `WASD` 自动进入键鼠模式并捕获指针，触摸屏幕自动切回触控；累加 `AMotionEvent` 批处理历史位移采样并按 **1:1 原始相对位移**送入游戏（由游戏内灵敏度滑块控制）；支持滚轮切换快捷栏、菜单/设置滚轮滚动；`onPause` 与失焦时自动释放指针捕获，避免鼠标丢失。
- **聊天框、告示牌与中文光标修复**：修复聊天框关闭后 `WASD` 失灵、单行聊天回车无法发送消息、`Tab` / `Shift+Tab` 补全与上下历史命令；修复告示牌多行回车换行、行尾删除及上下方向键按逻辑行移动；采用与 MCPE 1.1.4.51 渲染逻辑一致的混合光标偏移算法（前序行按 UTF-8 字节、当前行按 Unicode 码点），精准定位中英文混排光标。
- **现代 Android 震动适配**：适配 Android 5–16 破坏方块震动（API 33+ `VibrationAttributes`、API 26+ `VibrationEffect` + `AudioAttributes`、旧版回退）。
- **触屏低延迟与防回弹**：保留 Android 基于 VSYNC 的触控重采样与滤波，避免高频原始采样淹没队列导致视角回弹/抖动。

### 2. ARM32 翻译器整合（Throwback32）
- **纯 ARM64 手机运行支持**：通过 `--tb32` 整合 Throwback32 运行时，使 MCPE 1.1.4.51（`armeabi-v7a`）可直接运行在纯 64 位 Android 12+ 设备上。
- **通用宽屏、刘海屏与光标修复**：使用真实窗口边界（`getMaximumWindowMetrics()` / `LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS`）泛化宽屏适配，不硬编码特定屏幕比例；向 `createVirtualDisplay` 传入 `null` Surface，避免 Android 16 `PointerChoreographer` 劫持鼠标视口。
- **触屏 1:1 零拷贝直通**：宿主层 `GameWindow.touch` 在无缩放/无偏移时直接透传 `MotionEvent`，绕过额外拷贝与矩阵变换。

### 3. Toolbox 4.3 整合
- **单包整合与按需组合**：通过 `--toolbox` 将 Toolbox 4.3 整合进 MCPE 1.1.4.51，输出 4 字节对齐的**未签名 APK**，可与 `--desktop` 和 `--tb32` 自由叠加。
- **快捷键呼出**：启用 `--desktop` 或 Xposed 模块时，游戏中按 `B` 键即可呼出 Toolbox 菜单并自动释放鼠标（原版无 Toolbox 时安全透传、不吞键）。

### 4. 双 API Xposed 模块（`com.mc114.fix`）
- **新老框架通吃**：`minSdk 21`，单 APK 内置两个严格隔离的入口类——在最新 LSPosed 上自动走 **API 102**（`ModernXposedEntry`），在老手机 / 经典 Xposed / EdXposed / 太极上自动走 **Legacy API 82**（`LegacyXposedEntry`）；编译强制 `-Xlint:deprecation -Werror`，零已弃用 API。
- **自包含 Native Hook**：使用跨命名空间的 `dl_iterate_phdr` 定位 `libminecraftpe.so` / `libtbmenu.so` 并直接打 GOT/vtable 补丁，兼容独立 Toolbox 动态加载且零 `dlopen` 命名空间依赖；不 Hook `dispatchTouchEvent`，触屏事件零 Java 开销直达原生引擎。
- **动态作用域与目标应用校验**：`staticScope=false`，兼容改包名与新版共存；仅校验作用域内应用是否为 Minecraft（`com.mojang.minecraftpe.MainActivity` 类名、`NativeActivity` 继承及 MCPE JNI 方法签名），误勾无关应用（如聊天软件）时直接退出/`detach()` 且不加载 `.so`。Native Hook 通过 `dl_iterate_phdr` 动态解析 `libminecraftpe.so` 符号与重定位表，不强校验 1.1.4.51 硬编码偏移。

---

## 现场修补教程（Arch Linux + `uv`）

### 1. 准备原始 APK

请使用您本人合法拥有并自行备份的正版原始 APK（已在 MCPE 1.1.4.51 上测试；MCPE 侧采用动态 ELF 符号解析，不做严格哈希拒退，可尝试其他 1.1.x 子版本；Toolbox 4.3 适配仍针对 4.3 构建）：

| 文件名 | 应用与版本 | `versionCode` | 说明 |
| --- | --- | --- | --- |
| `MC.apk` | **Minecraft PE `1.1.4.51`** | `871010451` | `armeabi-v7a` |
| `Toolbox.apk` | **Toolbox for Minecraft: PE `4.3`** | `54` | 包名 `io.mrarm.mctoolbox` |

将两者放到任意本地目录，并在运行 `patcher/patch.py` 时通过 `--mc` / `--toolbox`（以及启用 Throwback32 时的 `--tb32`）显式传入路径。只要内部类名与原生库仍是 MCPE 1.1.4.51 / Toolbox 4.3，自行改过包名的 APK 也可直接作为输入（输出统一使用项目固定包名，见第 4 节表格）。

### 2. 安装依赖（Arch Linux）

使用 `uv` 管理 Python 环境（仓库已提供 `pyproject.toml`，无第三方 Python 依赖）：

```sh
# 官方仓库依赖
sudo pacman -S --needed uv curl clang lld llvm jdk-openjdk android-tools unzip

# AUR 依赖（apktool 与 build-tools：aapt / aapt2 / zipalign / apksigner）
paru -S --needed android-apktool android-sdk-build-tools
```

> `jadx` 和 `ripgrep` 仅在逆向或排查问题时需要，普通修补可以不装。

如果构建 **64-bit-only 手机环境支持**（需要 `android.jar` 和 `d8`），请确保已安装 Android SDK Platform 36 和 build-tools 36.0.0，例如通过 `sdkmanager` 安装到 `~/Android/android-sdk`：

```sh
export ANDROID_HOME="$HOME/Android/android-sdk"
mkdir -p "$ANDROID_HOME"
# 若已安装 cmdline-tools，可执行：
sdkmanager --sdk_root="$ANDROID_HOME" "platforms;android-36" "build-tools;36.0.0"
```

也可以改用 AUR 的 `android-platform` 包并通过 `ANDROID_HOME` 指向对应 SDK 目录。

### 3. 准备 Throwback32 翻译层（构建 64-bit-only 版需要）

需要打包 Throwback32 时，通过 `--tb32 /path/to/armbat.apk`（或别名 `--armbat`）显式传入 Throwback32 APK（支持上游发布包或自行编译包）：

- **上游发布包**：从 [Throwback32 v0.1.8](https://github.com/Khang5687/throwback32/releases/tag/v0.1.8) 下载 `armbat-0.1.8-9.apk`。
- **上游源码仓库**：[Khang5687/throwback32](https://github.com/Khang5687/throwback32)

### 4. 运行现场修补

传入对应 APK 路径即自动启用对应功能，可自由叠加（至少指定 `--toolbox`、`--desktop`、`--tb32` 中的一个）：

| 参数 | 说明 |
| --- | --- |
| `--mc <path>` | MCPE 1.1.4.51 APK（必填） |
| `--toolbox <path>` | 传入即整合 Toolbox 4.3 |
| `--tb32 <path>` | 传入即整合 Throwback32（别名 `--armbat`） |
| `--desktop` | 修补键鼠、指针捕获、输入法与中英文光标 |

常用示例：

```sh
# 1. 全功能构建（整合 Toolbox + 键鼠补丁 + Throwback32）
uv run patcher/patch.py --mc MC.apk --toolbox Toolbox.apk --tb32 armbat.apk --desktop

# 2. 原版 MC 只修补键鼠
uv run patcher/patch.py --mc MC.apk --desktop

# 3. 仅整合 MC 与 Toolbox（适合搭配 Xposed 模块）
uv run patcher/patch.py --mc MC.apk --toolbox Toolbox.apk
```

输出说明（**均为已对齐的未签名 APK，本项目不提供签名密钥或自动签名**）：

| 输出文件 | 包名 | 说明 |
| --- | --- | --- |
| `Minecraft-1.1.4.51-Toolbox-4.3-armv7-unsigned.apk` | `local.mcpe114.toolbox` | 整合 Toolbox 后的 ARMv7 包（传了 `--toolbox`） |
| `Minecraft-1.1.4.51-Toolbox-4.3-Throwback32-unsigned.apk` | `local.mcpe114.tb32box` | 整合 Toolbox + Throwback32 的双 ABI 包（传了 `--toolbox --tb32`） |
| `Minecraft-1.1.4.51-armv7-unsigned.apk` | `local.mcpe114.vanilla` | 原版 MC 修补后的 ARMv7 包（未传 `--toolbox`） |
| `Minecraft-1.1.4.51-Throwback32-unsigned.apk` | `local.mcpe114.tb32` | 原版 MC + Throwback32 双 ABI 包（传了 `--tb32`、未传 `--toolbox`） |

### 5. 键鼠与交互简表（启用 `--desktop` 时）

- **视角与移动**：进入世界后移动鼠标或按 `WASD` 自动进入键鼠模式并捕获鼠标；触摸屏幕自动切回触控。
- **Toolbox 菜单**：游戏中按 `B` 打开 Toolbox（自动释放鼠标）；按 `Esc` 返回游戏。
- **滚轮**：游戏中切换快捷栏；菜单/设置中滚动悬停列表。
- **聊天框**：支持 `Tab` / `Shift+Tab` 命令补全、上下方向键切换历史命令、回车发送；关闭后恢复 `WASD` 控制。
- **告示牌与中文光标**：支持多行回车换行、行尾删除、上下键按逻辑行移动，以及中英文混排光标精准定位。

---

## Xposed 模块（双 API：Legacy 82 + LSPosed 102，包名 `com.mc114.fix`）

面向**原生支持 ARM32 (`armeabi-v7a`)** 的 **Android 5.0+** 手机：单 APK 自动适配新老框架——最新 LSPosed 识别 `META-INF/xposed/module.prop` 并加载 `ModernXposedEntry`（API 102）；旧版环境读取 `AndroidManifest.xml` 与 `assets/xposed_init` 并加载 `LegacyXposedEntry`（API 82），两者严格隔离、不会冲突或重复 Hook。

> **职责边界**：本 Xposed 模块**仅用于原生 ARM32 进程**，**不处理 32-bit → 64-bit 指令集翻译**，也无法直接作用于运行在 Throwback32 翻译层里的 32 位游戏（纯 ARM64 宿主进程无法加载 `armeabi-v7a` 的 Hook `.so`，且客体 `libminecraftpe.so` 位于 Dynarmic 虚拟地址空间内）。纯 ARM64 手机请使用上文的现场修补方案并同时传入 `--tb32` 与 `--desktop`。

1. 前往本仓库 **GitHub Releases** 下载未签名的 `MCPE-1.1.4.51-Desktop-Xposed-unsigned.apk`（及 `SHA256SUMS.txt`），**自行签名后安装**。
2. 在 Xposed / LSPosed 管理器中启用模块 **`com.mc114.fix`**，并勾选目标作用域（模块使用**动态作用域** `staticScope=false`）：
   - 默认推荐作用域：`com.mojang.minecraftpe`、`com.mojang.minecraftpe114`、`io.mrarm.mctoolbox`、`local.mcpe114.toolbox`（从独立 Toolbox 启动游戏时，MC 运行在 `io.mrarm.mctoolbox` 进程内，需勾选 Toolbox）。
   - **改包名以与新版共存**：无需我们预先枚举包名，**即使 LSPosed 没有把它显示在“推荐应用”里，直接在管理器作用域中手动勾上你的新包名即可**（原版改包名 MC 与改包名 Toolbox 均按内部类名与 `libminecraftpe.so` 特征识别并校验）。
3. 强制停止并重新启动游戏即可生效（若加载了 Toolbox 的 `libtbmenu.so`，会自动启用 `B` 键打开菜单）。

### GitHub Actions 自动发布

仓库的 `.github/workflows/release-xposed.yml` **仅构建未签名的 Xposed 模块**（不会运行 `patcher/`），构建结果**直传 GitHub Release**（不经过 GitHub Actions Artifact，也不包含任何签名）：

- 推送 `v*` 标签自动发布：`git tag v1.0.0 && git push origin v1.0.0`
- 或在 GitHub Actions 页面手动触发 `Release Xposed Module`（可自定义 Release tag，默认 `xposed-latest`）

---

## 许可证

本仓库代码基于 **GPL-3.0-or-later** 许可证开源，详见 [`LICENSE`](LICENSE)。第三方组件许可与商标声明见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)，上游 [Throwback32](https://github.com/Khang5687/throwback32) 的原始许可与声明保留在 [`patcher/notices/throwback32/`](patcher/notices/throwback32/) 中。
