#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Standalone zero-NDK builder for the dual-API (Legacy Xposed 82 + LSPosed 102) APK.

Outputs: xposed/build/MCPE-1.1.4.51-Desktop-Xposed-unsigned.apk
"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import urllib.request
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parent
APP = ROOT / 'app'
MAIN = APP / 'src/main'
BUILD = ROOT / 'build'
DEPS = BUILD / 'deps'
OUT = BUILD / 'MCPE-1.1.4.51-Desktop-Xposed-unsigned.apk'

LEGACY_API_URL = 'https://api.xposed.info/de/robv/android/xposed/api/82/api-82.jar'
LEGACY_API_JAR = DEPS / 'api-82.jar'

MODERN_API_URL = 'https://repo1.maven.org/maven2/io/github/libxposed/api/102.0.0/api-102.0.0.aar'
MODERN_API_AAR = DEPS / 'api-102.0.0.aar'
MODERN_API_JAR = DEPS / 'api-102.0.0.jar'


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def find_sdk():
    candidates = [
        os.environ.get('ANDROID_HOME'),
        os.environ.get('ANDROID_SDK_ROOT'),
        str(Path.home() / 'Android/android-sdk'),
        str(Path.home() / 'Android/Sdk'),
        '/opt/android-sdk',
    ]
    for c in candidates:
        if c and Path(c).is_dir() and (Path(c) / 'platforms').is_dir():
            return Path(c)
    raise FileNotFoundError('Android SDK not found. Set ANDROID_HOME or ANDROID_SDK_ROOT.')


def find_android_jar(sdk):
    preferred = sdk / 'platforms/android-36/android.jar'
    if preferred.is_file():
        return preferred
    jars = sorted((sdk / 'platforms').glob('android-*/android.jar'))
    if not jars:
        raise FileNotFoundError(f'No android.jar found under {sdk / "platforms"}')
    return jars[-1]


def find_tool(sdk, name):
    found = shutil.which(name)
    if found:
        return Path(found)
    matches = sorted((sdk / 'build-tools').glob(f'*/{name}'))
    if matches:
        return matches[-1]
    cmd_tool = sdk / 'cmdline-tools/latest/bin' / name
    if cmd_tool.is_file():
        return cmd_tool
    raise FileNotFoundError(f'{name} not found in PATH or {sdk / "build-tools"}')


def ensure_api_jars():
    DEPS.mkdir(parents=True, exist_ok=True)
    if not LEGACY_API_JAR.is_file():
        print(f'Downloading {LEGACY_API_URL} ...')
        LEGACY_API_JAR.write_bytes(urllib.request.urlopen(LEGACY_API_URL, timeout=30).read())
    if not MODERN_API_JAR.is_file():
        print(f'Downloading {MODERN_API_URL} ...')
        if not MODERN_API_AAR.is_file():
            MODERN_API_AAR.write_bytes(urllib.request.urlopen(MODERN_API_URL, timeout=30).read())
        with ZipFile(MODERN_API_AAR) as aar:
            MODERN_API_JAR.write_bytes(aar.read('classes.jar'))
    return LEGACY_API_JAR, MODERN_API_JAR


def build_native_stub(stubs_dir, soname, symbols):
    c_file = stubs_dir / f'{soname}.c'
    so_file = stubs_dir / soname
    lines = [f'void {sym}(void) {{}}' for sym in symbols]
    c_file.write_text('\n'.join(lines) + '\n')
    run('clang', '--target=armv7a-linux-androideabi21', '-march=armv7-a', '-mthumb',
        '-mfpu=vfpv3-d16', '-mfloat-abi=softfp', '-ffreestanding', '-fPIC', '-shared',
        '-nostdlib', '-fuse-ld=lld', f'-Wl,-soname,{soname}', c_file, '-o', so_file)
    return so_file


def build_native():
    out_dir = BUILD / 'native/armeabi-v7a'
    stubs_dir = BUILD / 'stubs'
    headers = BUILD / 'headers'
    out_dir.mkdir(parents=True, exist_ok=True)
    stubs_dir.mkdir(parents=True, exist_ok=True)
    headers.mkdir(parents=True, exist_ok=True)

    # JDK's jni.h includes stdio.h without needing any of its types.
    (headers / 'stdio.h').write_text('')
    jni = Path(shutil.which('javac')).resolve().parents[1] / 'include'

    build_native_stub(stubs_dir, 'libandroid.so', [
        'AInputEvent_getType',
        'AInputEvent_getSource',
        'AKeyEvent_getKeyCode',
        'AKeyEvent_getAction',
        'AKeyEvent_getMetaState',
        'AKeyEvent_getRepeatCount',
        'AMotionEvent_getAction',
        'AMotionEvent_getButtonState',
        'AMotionEvent_getEdgeFlags',
        'AMotionEvent_getAxisValue',
        'AMotionEvent_getX',
        'AMotionEvent_getY',
        'AMotionEvent_getHistorySize',
        'AMotionEvent_getHistoricalX',
        'AMotionEvent_getHistoricalY',
        'AMotionEvent_getHistoricalAxisValue',
    ])
    build_native_stub(stubs_dir, 'liblog.so', ['__android_log_print'])
    build_native_stub(stubs_dir, 'libdl.so', ['dlopen', 'dlsym', 'dladdr'])
    libc_c = stubs_dir / 'libc.so.c'
    libc_so = stubs_dir / 'libc.so'
    libc_c.write_text(
        'unsigned long __stack_chk_guard = 0;\n'
        'void __stack_chk_fail(void) {}\n'
        'void mprotect(void) {}\n'
        'void dl_iterate_phdr(void) {}\n'
    )
    run('clang', '--target=armv7a-linux-androideabi21', '-march=armv7-a', '-mthumb',
        '-mfpu=vfpv3-d16', '-mfloat-abi=softfp', '-ffreestanding', '-fPIC', '-shared',
        '-nostdlib', '-fuse-ld=lld', '-Wl,-soname,libc.so', libc_c, '-o', libc_so)

    so_out = out_dir / 'libmcpe_desktop.so'
    run('clang', '--target=armv7a-linux-androideabi21', '-march=armv7-a', '-mthumb',
        '-mfpu=vfpv3-d16', '-mfloat-abi=softfp', '-ffreestanding', '-fPIC', '-O2',
        '-Wall', '-Wextra', '-Werror', '-fvisibility=hidden', '-shared', '-nostdlib',
        '-fuse-ld=lld',
        '-I', headers, '-I', jni, '-I', jni / 'linux', '-I', MAIN / 'cpp',
        MAIN / 'cpp/mcpe_desktop_hook.c',
        '-Wl,-soname,libmcpe_desktop.so,--hash-style=both,-z,now,-z,relro,-z,max-page-size=16384',
        '-L', stubs_dir, '-landroid', '-llog', '-ldl', '-lc',
        '-o', so_out)
    return so_out


def build_dex(android_jar, legacy_jar, modern_jar, d8):
    classes = BUILD / 'classes'
    if classes.exists():
        shutil.rmtree(classes)
    classes.mkdir(parents=True, exist_ok=True)
    sources = sorted((MAIN / 'java').rglob('*.java'))
    cp = f'{android_jar}{os.pathsep}{legacy_jar}{os.pathsep}{modern_jar}'
    run('javac', '--release', '17', '-Xlint:deprecation', '-Werror', '-Xlint:-classfile',
        '-classpath', cp, '-d', classes, *sources)
    class_files = sorted(classes.rglob('*.class'))
    run(d8, '--min-api', '21', '--lib', android_jar,
        '--classpath', legacy_jar, '--classpath', modern_jar,
        '--output', classes, *class_files)
    return classes / 'classes.dex'


def build_resources(aapt2, android_jar):
    res_zip = BUILD / 'res.zip'
    base_apk = BUILD / 'base.apk'
    run(aapt2, 'compile', '--dir', MAIN / 'res', '-o', res_zip)
    run(aapt2, 'link', '-I', android_jar,
        '--manifest', MAIN / 'AndroidManifest.xml',
        '--min-sdk-version', '21',
        '--target-sdk-version', '36',
        '--version-code', '1',
        '--version-name', '1.0.0',
        '-o', base_apk,
        res_zip)
    return base_apk


def main():
    sdk = find_sdk()
    android_jar = find_android_jar(sdk)
    aapt2 = find_tool(sdk, 'aapt2')
    d8 = find_tool(sdk, 'd8')
    zipalign = find_tool(sdk, 'zipalign')
    legacy_jar, modern_jar = ensure_api_jars()

    so_file = build_native()
    dex_file = build_dex(android_jar, legacy_jar, modern_jar, d8)
    base_apk = build_resources(aapt2, android_jar)

    unsigned = BUILD / 'unsigned.apk'
    with ZipFile(base_apk) as base, ZipFile(unsigned, 'w') as dest:
        for item in base.infolist():
            dest.writestr(item, base.read(item))
        dest.write(dex_file, 'classes.dex', ZIP_DEFLATED)
        dest.write(MAIN / 'assets/xposed_init', 'assets/xposed_init', ZIP_DEFLATED)
        for meta in sorted((MAIN / 'resources/META-INF/xposed').iterdir()):
            if meta.is_file():
                dest.write(meta, f'META-INF/xposed/{meta.name}', ZIP_DEFLATED)
        dest.write(so_file, 'lib/armeabi-v7a/libmcpe_desktop.so', ZIP_STORED)

    run(zipalign, '-f', '-p', '4', unsigned, OUT)
    run(zipalign, '-c', '-p', '4', OUT)
    print(hashlib.sha256(OUT.read_bytes()).hexdigest(), OUT)


if __name__ == '__main__':
    main()
