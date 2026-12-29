# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the dual-ABI edition around Throwback32 0.1.8. Run merge.py first."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from merge import PATCH, ROOT, BUILD, OUT, VANILLA_OUT, MC, ASSET_PATCH, SRC, armv7_target, replace, run, finalize

RUNTIME = Path(os.environ.get('ARMBAT_APK', str(BUILD / 'armbat.apk'))).resolve()
HOST = BUILD / 'tbhost'
DUAL = ROOT / 'Minecraft-1.1.4.51-Toolbox-4.3-Throwback32-unsigned.apk'
HOST_ID = 'local.mcpe114.tb32box'
VANILLA_DUAL = ROOT / 'Minecraft-1.1.4.51-Throwback32-unsigned.apk'
VANILLA_HOST_ID = 'local.mcpe114.tb32'


def dual_target(merge_toolbox=True):
    return (DUAL, HOST_ID) if merge_toolbox else (VANILLA_DUAL, VANILLA_HOST_ID)


def method(path, signature, code):
    s = path.read_text()
    i = s.index('\n', s.index('.method ' + signature))
    path.write_text(s[:i] + '\n' + code + '\n' + s[s.index('.end method', i):])


def patch_host_display(runtime, main):
    # Always apply fullscreen sizing and Android 16 virtual display null-surface fix.
    method(main, 'private final hideSystemNav()V', '''    .locals 0
    invoke-static {p0}, Llocal/mcpe/GameWindow;->fullscreen(Landroid/app/Activity;)V
    return-void''')
    launcher = runtime / 'GuestLauncher.smali'
    # Keep the stock widescreen algorithm, but feed it the actual window
    # bounds. With the legacy host SDK the resources can exclude system bars.
    s = launcher.read_text()
    pos = s.index('    .line 3812\n', s.index('.method private final virtualSize('))
    start = s.index('    invoke-virtual {p0}, Landroid/app/Activity;->getResources()', pos)
    end = s.index('    .line 3813\n', start)
    launcher.write_text(s[:start] + '''    invoke-static {p0}, Llocal/mcpe/GameWindow;->panel(Landroid/app/Activity;)Landroid/util/DisplayMetrics;
    move-result-object p0

''' + s[end:])
    # Keep Throwback32's stock uniform aspect-preserving GuestFrame.fit().
    # Pass a null Surface to createVirtualDisplay so Android 16 keeps
    # armbat-guest OFF (it is never rendered into) and PointerChoreographer
    # does not hijack the mouse cursor viewport to the virtual display.
    vdisp = launcher.read_text()
    old_head = '''.method private final createVirtualDisplay(III)Ldev/armbat/GuestLauncher$VirtualScreen;
    .locals 7'''
    new_head = '''.method private final createVirtualDisplay(III)Ldev/armbat/GuestLauncher$VirtualScreen;
    .locals 8'''
    if vdisp.count(old_head) != 1:
        raise ValueError('Unexpected createVirtualDisplay header')
    vdisp = vdisp.replace(old_head, new_head, 1)
    old_surf = '''    new-instance v5, Landroid/view/Surface;

    invoke-direct {v5, p0}, Landroid/view/Surface;-><init>(Landroid/graphics/SurfaceTexture;)V'''
    new_surf = old_surf + '''

    move-object v7, v5

    const/4 v5, 0x0'''
    if vdisp.count(old_surf) != 1:
        raise ValueError('Unexpected createVirtualDisplay surface creation')
    vdisp = vdisp.replace(old_surf, new_surf, 1)
    old_ret = '    invoke-direct {p2, p1, v5, p0}, Ldev/armbat/GuestLauncher$VirtualScreen;-><init>(Landroid/hardware/display/VirtualDisplay;Landroid/view/Surface;Landroid/graphics/SurfaceTexture;)V'
    new_ret = '    invoke-direct {p2, p1, v7, p0}, Ldev/armbat/GuestLauncher$VirtualScreen;-><init>(Landroid/hardware/display/VirtualDisplay;Landroid/view/Surface;Landroid/graphics/SurfaceTexture;)V'
    if vdisp.count(old_ret) != 1:
        raise ValueError('Unexpected VirtualScreen constructor call')
    vdisp = vdisp.replace(old_ret, new_ret, 1)
    launcher.write_text(vdisp)


def patch_host_desktop(runtime, main):
    # This interface is implemented by Throwback32's existing JNI methods.
    # Keep all of the integration in the host dex; the guest stays identical.
    bridge = 'Llocal/mcpe/GameWindow;'
    frame_type = 'Ldev/armbat/GuestLauncher$GuestFrame;'
    activity = 'Ldev/armbat/MainActivity;'
    natives = runtime / 'GuestNatives.smali'
    replace(natives, '.source "GuestNatives.kt"', '.source "GuestNatives.kt"\n.implements Llocal/mcpe/GameWindow$Queue;')
    frame = runtime / 'GuestLauncher$GuestFrame.smali'
    launcher = runtime / 'GuestLauncher.smali'
    for path in (main, frame):
        replace(path, '# instance fields', '# instance fields\n.field public mcWindow:' + bridge)
    # Install on the actual activity once the guest has its input queue.
    anchor = '    .line 2538\n    :cond_3\n    iput-object p1, p0, Ldev/armbat/GuestLauncher;->hosted:Ldev/armbat/GuestLauncher$Hosted;'
    replace(launcher, anchor, anchor + '''
    iget-object v0, p0, Ldev/armbat/GuestLauncher;->host:Landroid/app/Activity;
    check-cast v0, Ldev/armbat/MainActivity;
    invoke-virtual {p1}, Ldev/armbat/GuestLauncher$Hosted;->getFrame()Ldev/armbat/GuestLauncher$GuestFrame;
    move-result-object v1
    invoke-virtual {p1}, Ldev/armbat/GuestLauncher$Hosted;->getActivity()Landroid/app/Activity;
    move-result-object v2
    sget-object v3, Ldev/armbat/GuestNatives;->INSTANCE:Ldev/armbat/GuestNatives;
    invoke-static {v1,v2,v3}, Llocal/mcpe/GameWindow;->attach(Landroid/widget/FrameLayout;Landroid/app/Activity;Llocal/mcpe/GameWindow$Queue;)Llocal/mcpe/GameWindow;
    move-result-object v2
    iput-object v2, v0, Ldev/armbat/MainActivity;->mcWindow:Llocal/mcpe/GameWindow;
    iput-object v2, v1, Ldev/armbat/GuestLauncher$GuestFrame;->mcWindow:Llocal/mcpe/GameWindow;''')
    # Retain the existing Back handling. All other keys previously bypassed
    # the virtual NativeActivity's AInputQueue.
    key = '.method public dispatchKeyEvent(Landroid/view/KeyEvent;)Z\n    .locals 2'
    replace(main, key, key + '''
    iget-object v0, p0, Ldev/armbat/MainActivity;->mcWindow:Llocal/mcpe/GameWindow;
    if-eqz v0, :original_key
    invoke-virtual {v0,p1}, Llocal/mcpe/GameWindow;->key(Landroid/view/KeyEvent;)Z
    move-result v0
    if-eqz v0, :original_key
    return v0
    :original_key''')
    replace(main, '.method public onWindowFocusChanged(Z)V\n    .locals 0',
            '''.method public onWindowFocusChanged(Z)V
    .locals 1
    iget-object v0, p0, Ldev/armbat/MainActivity;->mcWindow:Llocal/mcpe/GameWindow;
    if-eqz v0, :normal_focus
    invoke-virtual {v0, p1}, Llocal/mcpe/GameWindow;->windowFocusChanged(Z)V
    :normal_focus''')
    replace(main, '.method protected onPause()V\n    .locals 2',
            '''.method protected onPause()V
    .locals 2
    iget-object v0, p0, Ldev/armbat/MainActivity;->mcWindow:Llocal/mcpe/GameWindow;
    if-eqz v0, :mc_no_pause
    invoke-virtual {v0}, Llocal/mcpe/GameWindow;->pause()V
    :mc_no_pause''')
    replace(main, '.method protected onDestroy()V\n    .locals 1',
            '''.method protected onDestroy()V
    .locals 1
    iget-object v0, p0, Ldev/armbat/MainActivity;->mcWindow:Llocal/mcpe/GameWindow;
    if-eqz v0, :mc_no_destroy
    invoke-virtual {v0}, Llocal/mcpe/GameWindow;->pause()V
    :mc_no_destroy''')
    with frame.open('a') as f:
        f.write(f"""
.method public dispatchKeyEventPreIme(Landroid/view/KeyEvent;)Z
    .locals 1
    iget-object v0, p0, {frame_type}->mcWindow:{bridge}
    if-eqz v0, :other
    invoke-virtual {{v0, p1}}, {bridge}->preImeKey(Landroid/view/KeyEvent;)Z
    move-result v0
    if-eqz v0, :other
    return v0
    :other
    invoke-super {{p0, p1}}, Landroid/widget/FrameLayout;->dispatchKeyEventPreIme(Landroid/view/KeyEvent;)Z
    move-result v0
    return v0
.end method
""")
    with main.open('a') as f:
        f.write(f"""
.method public mcCapture(Z)Z
    .locals 1
    iget-object v0, p0, {activity}->mcWindow:{bridge}
    if-eqz v0, :no_window
    invoke-virtual {{v0, p1}}, {bridge}->setCapture(Z)Z
    move-result v0
    return v0
    :no_window
    const/4 v0, 0x0
    return v0
.end method
""")
    # Intercept hovering and clicks before Android distributes them to child
    # views. Captured mouse events instead follow the focused frame's path.
    for file, owner, parent, event, captured in [
            (main, activity, 'Landroidx/activity/ComponentActivity;', 'dispatchGenericMotionEvent', 0),
            (main, activity, 'Landroidx/activity/ComponentActivity;', 'dispatchTouchEvent', 0),
            (frame, frame_type, 'Landroid/widget/FrameLayout;', 'dispatchCapturedPointerEvent', 1)]:
        with file.open('a') as f:
            f.write(f"""
.method public {event}(Landroid/view/MotionEvent;)Z
    .locals 2
    iget-object v0, p0, {owner}->mcWindow:{bridge}
    if-eqz v0, :other
    const/4 v1, {captured}
    invoke-virtual {{v0,p1,v1}}, {bridge}->mouse(Landroid/view/MotionEvent;Z)Z
    move-result v0
    if-eqz v0, :other
    return v0
    :other
    invoke-super {{p0,p1}}, {parent}->{event}(Landroid/view/MotionEvent;)Z
    move-result v0
    return v0
.end method
""")


def configure(enable_desktop=True, merge_toolbox=True):
    _, host_id = dual_target(merge_toolbox)
    manifest = (PATCH / 'dual_manifest.xml').read_text()
    if host_id != HOST_ID:
        manifest = manifest.replace(HOST_ID, host_id)
    if not merge_toolbox:
        manifest = manifest.replace('Minecraft PE + Toolbox (TB32)', 'Minecraft PE (TB32)')
        manifest = manifest.replace('        <activity android:name="io.mrarm.xbl.XboxLoginActivity" android:exported="false"/>\n', '')
    (HOST / 'AndroidManifest.xml').write_text(manifest)
    meta = HOST / 'apktool.yml'
    replace(meta, 'minSdkVersion: 31', 'minSdkVersion: 21')
    replace(meta, 'targetSdkVersion: 36', 'targetSdkVersion: 28')
    replace(meta, 'versionCode: 9', 'versionCode: 871010455')
    replace(meta, 'versionName: 0.1.8', 'versionName: 1.1.4.51')
    # Keep the original first dex as-is. Only the runtime's second dex changes.
    shutil.rmtree(HOST / 'smali')
    shutil.rmtree(HOST / 'assets/dexopt')
    (HOST / 'res/mipmap-anydpi').rename(HOST / 'res/mipmap-anydpi-v26')
    # On a dual-ABI phone Android may run the ARMv7 activity directly.
    # Allow its existing fullscreen window to occupy the camera cutout too.
    for folder, mode in [('values', None), ('values-v28', 'shortEdges'), ('values-v30', 'always')]:
        dest = HOST / 'res' / folder
        dest.mkdir(exist_ok=True)
        item = f'<item name="android:windowLayoutInDisplayCutoutMode">{mode}</item>' if mode else ''
        (dest / 'mc_fullscreen.xml').write_text(
            '<resources><style name="MCFullscreen" parent="@android:style/Theme.NoTitleBar.Fullscreen">'
            + item + '</style></resources>')
    styles = HOST / 'res/values/styles.xml'
    replace(styles,
            '''    <style name="Theme.Armbat" parent="@android:style/Theme.Material.NoActionBar">
        <item name="android:windowBackground">#0a0b0c</item>
        <item name="android:colorAccent">#d8a657</item>
        <item name="android:statusBarColor">#0a0b0c</item>
        <item name="android:navigationBarColor">#0a0b0c</item>
        <item name="android:windowLightStatusBar">false</item>
        <item name="android:windowLightNavigationBar">false</item>
    </style>''',
            '''    <style name="Theme.Armbat" parent="@android:style/Theme.Material.NoActionBar">
        <item name="android:windowBackground">#0a0b0c</item>
        <item name="android:colorAccent">#d8a657</item>
        <item name="android:statusBarColor">@android:color/transparent</item>
        <item name="android:navigationBarColor">@android:color/transparent</item>
        <item name="android:windowDrawsSystemBarBackgrounds">true</item>
        <item name="android:windowFullscreen">true</item>
        <item name="android:windowLightStatusBar">false</item>
        <item name="android:windowLightNavigationBar">false</item>
    </style>''')
    armbat_base = (
        '<item name="android:windowBackground">#0a0b0c</item>'
        '<item name="android:colorAccent">#d8a657</item>'
        '<item name="android:statusBarColor">@android:color/transparent</item>'
        '<item name="android:navigationBarColor">@android:color/transparent</item>'
        '<item name="android:windowDrawsSystemBarBackgrounds">true</item>'
        '<item name="android:windowFullscreen">true</item>'
        '<item name="android:windowLightStatusBar">false</item>'
        '<item name="android:windowLightNavigationBar">false</item>'
    )
    for folder, extra in [
        ('values-v28', '<item name="android:windowLayoutInDisplayCutoutMode">shortEdges</item>'),
        ('values-v29', '<item name="android:windowLayoutInDisplayCutoutMode">shortEdges</item>'
                       '<item name="android:enforceStatusBarContrast">false</item>'
                       '<item name="android:enforceNavigationBarContrast">false</item>'),
        ('values-v30', '<item name="android:windowLayoutInDisplayCutoutMode">always</item>'
                       '<item name="android:enforceStatusBarContrast">false</item>'
                       '<item name="android:enforceNavigationBarContrast">false</item>'),
    ]:
        dest = HOST / 'res' / folder
        dest.mkdir(exist_ok=True)
        (dest / 'armbat_fullscreen.xml').write_text(
            '<resources><style name="Theme.Armbat" parent="@android:style/Theme.Material.NoActionBar">'
            + armbat_base + extra + '</style></resources>')
    with ZipFile(MC) as mc:
        for name in mc.namelist():
            if name.startswith('res/drawable-') and name.endswith('/icon.png'):
                density = name.split('/')[1].replace('drawable-', 'mipmap-')
                dest = HOST / 'res' / density
                dest.mkdir(exist_ok=True)
                (dest / 'game_icon.png').write_bytes(mc.read(name))
    runtime = HOST / 'smali_classes2/dev/armbat'
    # The embedded launcher has no Settings screen. Use GuestLauncher's own
    # widescreen sizing and input mapping, including on existing installations.
    method(runtime / 'GuestScreen.smali', 'public final widescreen(Landroid/content/Context;)Z',
           '''    .locals 1
    const/4 v0, 0x1
    return v0''')
    # Rebase the release's compiled application ID and provider authorities.
    for file in runtime.glob('*.smali'):
        text = file.read_text()
        if '"dev.throwback32' in text:
            file.write_text(text.replace('"dev.throwback32', '"' + host_id))
    app = runtime / 'ArmbatApp.smali'
    marker = '    invoke-super {p0}, Landroid/app/Application;->onCreate()V'
    replace(app, marker, marker + '''
    invoke-static {p0}, Llocal/mcpe/Embedded;->initialize(Landroid/content/Context;)Z
    move-result v0
    if-nez v0, :use_guest
    return-void
    :use_guest''')
    storage = runtime / 'GuestStorage.smali'
    # Never run the container's legacy folder migration on Android's real
    # shared-storage root. Keep runtime logs and scratch data app-private.
    method(storage, 'private final moveLowerCase(Ljava/lang/String;Ljava/lang/String;)V',
           '    .locals 0\n    return-void')
    method(storage, 'public final obbDir(Ljava/lang/String;)Ljava/io/File;', '''    .locals 3
    invoke-static {}, Llocal/mcpe/Embedded;->privateData()Ljava/io/File;
    move-result-object v0
    const-string v1, "obb"
    new-instance v2, Ljava/io/File;
    invoke-direct {v2,v0,v1}, Ljava/io/File;-><init>(Ljava/io/File;Ljava/lang/String;)V
    return-object v2''')
    replace(runtime / 'ArmbatLog.smali',
            'invoke-virtual {v4}, Ldev/armbat/GuestStorage;->root()Ljava/io/File;',
            'invoke-static {}, Llocal/mcpe/Embedded;->privateData()Ljava/io/File;')
    for name, function, result in [('dataDir(Ljava/lang/String;)', 'privateData', 'Ljava/io/File;'),
                                   ('root()', 'storage', 'Ljava/io/File;'), ('isAvailable()', 'storageAllowed', 'Z')]:
        ret = 'return' if result == 'Z' else 'return-object'
        move = 'move-result' if result == 'Z' else 'move-result-object'
        method(storage, 'public final ' + name + result, f'''    .locals 1
    invoke-static {{}}, Llocal/mcpe/Embedded;->{function}(){result}
    {move} v0
    {ret} v0''')
    # Keep the upstream guest lifecycle, activity management and back handling.
    # Replace the library / import shell with one private, bundled game.
    main = runtime / 'MainActivity.smali'
    s = main.read_text()
    start = s.index('    .line 222\n', s.index('.method protected onCreate(Landroid/os/Bundle;)V'))
    s = s[:start] + '''    invoke-static {p0}, Llocal/mcpe/GameWindow;->fullscreen(Landroid/app/Activity;)V
    new-instance v0, Landroid/widget/ProgressBar;
    invoke-direct {v0,p0}, Landroid/widget/ProgressBar;-><init>(Landroid/content/Context;)V
    invoke-virtual {p0,v0}, Landroid/app/Activity;->setContentView(Landroid/view/View;)V
    iget-object v0, p0, Ldev/armbat/MainActivity;->guest:Ldev/armbat/GuestLauncher;
    invoke-static {}, Llocal/mcpe/Embedded;->archive()Ljava/lang/String;
    move-result-object v1
    const/4 v2, 0x0
    new-instance v3, Llocal/mcpe/EmbeddedResult;
    invoke-direct {v3,p0}, Llocal/mcpe/EmbeddedResult;-><init>(Landroid/app/Activity;)V
    invoke-virtual {v0,v1,v2,v3}, Ldev/armbat/GuestLauncher;->launch(Ljava/lang/String;Landroid/os/Bundle;Lkotlin/jvm/functions/Function1;)V
    return-void
''' + s[s.index('.end method', start):]
    main.write_text(s)
    method(main, 'private final showLibrary()V', '''    .locals 0
    invoke-virtual {p0}, Landroid/app/Activity;->finishAndRemoveTask()V
    return-void''')
    local = HOST / 'smali_classes2/local/mcpe'
    local.mkdir(parents=True)
    shutil.copyfile(PATCH / 'EmbeddedResult.smali', local / 'EmbeddedResult.smali')
    patch_host_display(runtime, main)
    if enable_desktop:
        patch_host_desktop(runtime, main)
    notices = HOST / 'assets/Throwback32'
    notices.mkdir()
    upstream_notices = PATCH / 'notices/throwback32'
    for file in ['LICENSE', 'NOTICE', 'LICENSING.md']:
        shutil.copyfile(upstream_notices / file, notices / file)
    shutil.copytree(upstream_notices / 'LICENSES', notices / 'LICENSES')
    (notices / 'MODIFICATIONS.txt').write_text(
        'Throwback32 v0.1.8 from https://github.com/Khang5687/throwback32.\n'
        'Local changes: fixed game launch, ABI selection, widescreen, storage, reduced permissions and keyboard/mouse forwarding.\n'
        'See embedded.py, Embedded.java, GameWindow.java, EmbeddedResult.smali and dual_manifest.xml.\n')


def find_sdk():
    candidates = [
        os.environ.get('ANDROID_HOME'),
        os.environ.get('ANDROID_SDK_ROOT'),
        str(Path.home() / 'Android/android-sdk'),
        str(Path.home() / 'Android/Sdk'),
        '/opt/android-sdk',
    ]
    for c in candidates:
        if c and Path(c).is_dir():
            p = Path(c)
            if (p / 'platforms').is_dir():
                return p
    raise FileNotFoundError('Android SDK not found. Set ANDROID_HOME or ANDROID_SDK_ROOT.')


def find_android_jar(sdk):
    preferred = sdk / 'platforms/android-36/android.jar'
    if preferred.is_file():
        return preferred
    jars = sorted((sdk / 'platforms').glob('android-*/android.jar'))
    if not jars:
        raise FileNotFoundError(f'No android.jar found under {sdk / "platforms"}')
    return jars[-1]


def find_d8(sdk):
    preferred = sdk / 'build-tools/36.0.0/d8'
    if preferred.is_file():
        return preferred
    found = shutil.which('d8')
    if found:
        return Path(found)
    d8s = sorted((sdk / 'build-tools').glob('*/d8'))
    if d8s:
        return d8s[-1]
    raise FileNotFoundError('d8 not found in Android SDK build-tools or PATH.')


def entry_dex():
    sdk = find_sdk()
    jar = find_android_jar(sdk)
    d8 = find_d8(sdk)
    classes = BUILD / 'entry'
    classes.mkdir(parents=True, exist_ok=True)
    run('javac', '--release', '11', '-classpath', jar, '-d', classes, PATCH / 'Embedded.java', PATCH / 'GameWindow.java')
    run(d8, '--min-api', '21', '--lib', jar, '--output', classes,
        *classes.glob('local/mcpe/*.class'))
    return (classes / 'classes.dex').read_bytes()


def build_dual(enable_desktop=True, merge_toolbox=True):
    game_apk, _ = armv7_target(merge_toolbox)
    dual_out, host_id = dual_target(merge_toolbox)
    if not RUNTIME.is_file():
        raise FileNotFoundError(f'Throwback32 APK not found: {RUNTIME}')
    run('apktool', 'd', '-f', RUNTIME, '-o', HOST)
    configure(enable_desktop=enable_desktop, merge_toolbox=merge_toolbox)
    router = entry_dex()
    base = BUILD / 'host-base.apk'
    run('apktool', 'b', HOST, '-o', base)
    unsigned = BUILD / 'dual-unsigned.apk'
    with ZipFile(base) as host, ZipFile(game_apk) as game, ZipFile(RUNTIME) as upstream, ZipFile(unsigned, 'w') as dest:
        for item in host.infolist():
            if item.filename != 'classes.dex':
                dest.writestr(item, host.read(item))
        dest.writestr('classes.dex', upstream.read('classes.dex'), ZIP_DEFLATED)
        dest.writestr('classes3.dex', router, ZIP_DEFLATED)
        dest.writestr('classes4.dex', game.read('classes.dex'), ZIP_DEFLATED)
        for item in game.infolist():
            if item.filename.startswith(('lib/', 'assets/')):
                data = game.read(item)
                if merge_toolbox and item.filename == ASSET_PATCH:
                    original = b'/data/data/local.mcpe114.toolbox/'
                    updated = f'/data/data/{host_id}/'.encode()
                    if len(original) != len(updated) or data.count(original) != 1:
                        raise ValueError('Unexpected ARMv7 storage path')
                    data = data.replace(original, updated)
                dest.writestr(item, data)
        dest.write(game_apk, 'assets/embedded/game.apk', ZIP_STORED)
    finalize(unsigned, dual_out)
    print(dual_out, hashlib.sha256(dual_out.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description='Build dual-ABI Throwback32 APK')
    parser.add_argument('--no-toolbox', action='store_true', help='Embed vanilla MC.apk instead of Toolbox merge')
    parser.add_argument('--no-desktop', action='store_true',
                        help='Skip desktop keyboard/mouse forwarding hooks')
    args = parser.parse_args()
    build_dual(enable_desktop=not args.no_desktop, merge_toolbox=not args.no_toolbox)


if __name__ == '__main__':
    main()
