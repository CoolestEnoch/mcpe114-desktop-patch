#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Composable on-site patcher for MCPE 1.1.4.51 (and optional Toolbox 4.3).

Arguments can be freely combined:
  --mc <path>        Path to MCPE 1.1.4.51 APK (required)
  --toolbox <path>   Merge Toolbox 4.3 into MCPE
  --tb32 <path>      Bundle Throwback32 for 64-bit-only Android 12+ phones
  --desktop          Patch desktop keyboard/mouse, pointer capture, IME, and CJK caret

All outputs are 4-byte-aligned unsigned APKs.
"""
import argparse
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(
        description='Composable on-site patcher for MCPE 1.1.4.51 (GPL-3.0-or-later)',
        epilog='Personal use only: supply your own legally owned APK backups. Do not redistribute patched APKs.',
    )
    parser.add_argument('--mc', type=Path, required=True,
                        help='Path to MCPE 1.1.4.51 APK')
    parser.add_argument('--toolbox', type=Path,
                        help='Merge Toolbox 4.3 from this APK path')
    parser.add_argument('--tb32', '--armbat', dest='tb32', type=Path,
                        help='Bundle Throwback32 from this APK path (armbat.apk)')
    parser.add_argument('--desktop', action='store_true',
                        help='Apply desktop keyboard/mouse & IME patches')
    args = parser.parse_args()

    merge_toolbox = args.toolbox is not None
    enable_throwback32 = args.tb32 is not None
    enable_desktop = args.desktop

    if not (merge_toolbox or enable_desktop or enable_throwback32):
        parser.error('Specify at least one of --toolbox, --desktop, or --tb32')

    if not args.mc.is_file():
        parser.error(f'--mc file not found: {args.mc}')
    if args.toolbox and not args.toolbox.is_file():
        parser.error(f'--toolbox file not found: {args.toolbox}')
    if args.tb32 and not args.tb32.is_file():
        parser.error(f'--tb32 file not found: {args.tb32}')

    os.environ['MC_APK'] = str(args.mc.resolve())
    if args.toolbox:
        os.environ['TOOLBOX_APK'] = str(args.toolbox.resolve())
    if args.tb32:
        os.environ['ARMBAT_APK'] = str(args.tb32.resolve())

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import merge
    import embedded

    merge.build_armv7(merge_toolbox=merge_toolbox, enable_desktop=enable_desktop)
    if enable_throwback32:
        embedded.build_dual(enable_desktop=enable_desktop, merge_toolbox=merge_toolbox)
    print('Notice: Output unsigned APK(s) are strictly for private personal use; do not redistribute.')


if __name__ == '__main__':
    main()
