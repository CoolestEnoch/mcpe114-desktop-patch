#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build MCPE 1.1.4.51 + Toolbox 4.3 using the supplied APKs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
from zipfile import ZipFile

PATCH = Path(__file__).resolve().parent
ROOT = PATCH.parent
BUILD = ROOT / 'build'
SRC = BUILD / 'merged'
OUT = ROOT / 'Minecraft-1.1.4.51-Toolbox-4.3-armv7-unsigned.apk'
PACKAGE = 'local.mcpe114.toolbox'
VANILLA_OUT = ROOT / 'Minecraft-1.1.4.51-armv7-unsigned.apk'
VANILLA_PACKAGE = 'local.mcpe114.vanilla'
ABI = 'armeabi-v7a'
MC = Path(os.environ.get('MC_APK', str(ROOT / 'MC.apk'))).resolve()
TB = Path(os.environ.get('TOOLBOX_APK', str(ROOT / 'Toolbox.apk'))).resolve()
ASSET_PATCH = 'assets/1.1/mods/io.mrarm.tml.assetpatch/native/armeabi-v7a/libassetpatch.so'


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def replace(file, old, new, count=1):
    s = file.read_text()
    if s.count(old) != count:
        raise ValueError(f'Unexpected {file} while replacing {old!r}')
    file.write_text(s.replace(old, new))


def fix_ime(game):
    # Put the text editor in the activity itself. A MATCH_PARENT PopupWindow
    # becomes a second full-size window on Throwback32's virtual display.
    show = game / 'MainActivity$5.smali'
    s = show.read_text()
    field = 'Lcom/mojang/minecraftpe/MainActivity;->keyboardInput:Lcom/mojang/minecraftpe/MainActivity$CustomEditText;'
    s = s.replace('Lcom/mojang/minecraftpe/MainActivity;->keyboardWindow:Landroid/widget/PopupWindow;',
                  field + '''
    invoke-virtual {v2}, Landroid/view/View;->getParent()Landroid/view/ViewParent;
    move-result-object v2''')
    replace_marker = '    :cond_0\n'
    if s.count(replace_marker) != 1:
        raise ValueError('Unexpected MainActivity$5 :cond_0')
    s = s.replace(replace_marker, replace_marker + '''    iget-object v2, p0, Lcom/mojang/minecraftpe/MainActivity$5;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    iget-object v3, v2, Lcom/mojang/minecraftpe/MainActivity;->keyboardInput:Lcom/mojang/minecraftpe/MainActivity$CustomEditText;
    iget-boolean v2, v2, Lcom/mojang/minecraftpe/MainActivity;->kbMultiLine:Z
    invoke-static {v2}, Ljava/lang/Boolean;->valueOf(Z)Ljava/lang/Boolean;
    move-result-object v2
    invoke-virtual {v3, v2}, Landroid/view/View;->setTag(Ljava/lang/Object;)V
    const/4 v2, 0x1
    iput-boolean v2, v3, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->syncing:Z
''', 1)
    attached_end = '''    invoke-virtual {v2, v3}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setSelection(I)V

    .line 400
    :goto_0'''
    if s.count(attached_end) != 1:
        raise ValueError('Unexpected MainActivity$5 attached end')
    s = s.replace(attached_end, '''    invoke-virtual {v2, v3}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setSelection(I)V
    invoke-virtual {v2}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v2
    invoke-static {v2, v3}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->caretOffset(Ljava/lang/CharSequence;I)I
    move-result v3
    iget-object v2, p0, Lcom/mojang/minecraftpe/MainActivity$5;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    iput v3, v2, Lcom/mojang/minecraftpe/MainActivity;->kbCursorPos:I
    iget-object v2, v2, Lcom/mojang/minecraftpe/MainActivity;->keyboardInput:Lcom/mojang/minecraftpe/MainActivity$CustomEditText;
    iput-boolean v5, v2, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->syncing:Z

    .line 400
    :goto_0''', 1)
    s = s[:s.index('    .line 387\n')] + '''
    iget-object v3, p0, Lcom/mojang/minecraftpe/MainActivity$5;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    new-instance v4, Landroid/widget/FrameLayout$LayoutParams;
    const/4 v5, 0x1
    invoke-direct {v4, v5, v5}, Landroid/widget/FrameLayout$LayoutParams;-><init>(II)V
    invoke-virtual {v3, v2, v4}, Landroid/app/Activity;->addContentView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V
    invoke-virtual {v2, v5}, Landroid/view/View;->setFocusableInTouchMode(Z)V
''' + s[s.index('    .line 395\n'):]
    if s.count('    .line 398\n') != 1:
        raise ValueError('Unexpected MainActivity$5 .line 398')
    s = s.replace('    .line 398\n', '''    invoke-virtual {v2}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v2
    invoke-static {v2, v3}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->caretOffset(Ljava/lang/CharSequence;I)I
    move-result v3
    iget-object v2, p0, Lcom/mojang/minecraftpe/MainActivity$5;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    iput v3, v2, Lcom/mojang/minecraftpe/MainActivity;->kbCursorPos:I
    iget-object v2, v2, Lcom/mojang/minecraftpe/MainActivity;->keyboardInput:Lcom/mojang/minecraftpe/MainActivity$CustomEditText;
    const/4 v3, 0x0
    iput-boolean v3, v2, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->syncing:Z
    .line 398
''', 1)
    s = s[:s.index('    .line 399\n')] + '''
    iget-object v2, p0, Lcom/mojang/minecraftpe/MainActivity$5;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    iget-object v2, v2, ''' + field + '''
    const/4 v3, 0x0
    invoke-virtual {v1, v2, v3}, Landroid/view/inputmethod/InputMethodManager;->showSoftInput(Landroid/view/View;I)Z
    return-void
.end method
'''
    show.write_text(s)
    hide = game / 'MainActivity$6.smali'
    s = hide.read_text()
    hide.write_text(s[:s.index('    .line 461\n')] + '''
    iget-object v1, p0, Lcom/mojang/minecraftpe/MainActivity$6;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    iget-object v2, v1, ''' + field + '''
    if-eqz v2, :done
    iput-object v3, v1, ''' + field + '''
    iput v3, v1, Lcom/mojang/minecraftpe/MainActivity;->kbCursorPos:I
    # Send hide to the editor's actual display before detaching its window
    # token. On Android 11+ this also cancels a pending insets show request.
    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I
    const/16 v1, 0x1e
    if-lt v0, v1, :hide_legacy
    invoke-virtual {v2}, Landroid/view/View;->getWindowInsetsController()Landroid/view/WindowInsetsController;
    move-result-object v0
    if-eqz v0, :hide_legacy
    invoke-static {}, Landroid/view/WindowInsets$Type;->ime()I
    move-result v1
    invoke-interface {v0, v1}, Landroid/view/WindowInsetsController;->hide(I)V
    :hide_legacy
    invoke-virtual {v2}, Landroid/view/View;->getRootView()Landroid/view/View;
    move-result-object v1
    invoke-virtual {v1}, Landroid/view/View;->getContext()Landroid/content/Context;
    move-result-object v1
    const-string v0, "input_method"
    invoke-virtual {v1, v0}, Landroid/content/Context;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/view/inputmethod/InputMethodManager;
    invoke-virtual {v2}, Landroid/view/View;->getWindowToken()Landroid/os/IBinder;
    move-result-object v1
    invoke-virtual {v0, v1, v3}, Landroid/view/inputmethod/InputMethodManager;->hideSoftInputFromWindow(Landroid/os/IBinder;I)Z
    invoke-virtual {v2}, Landroid/view/View;->getParent()Landroid/view/ViewParent;
    move-result-object v0
    if-eqz v0, :done
    check-cast v0, Landroid/view/ViewGroup;
    # Refocus the game's content instead of leaving input bound to the editor.
    invoke-virtual {v2}, Landroid/view/View;->clearFocus()V
    invoke-virtual {v2, v3}, Landroid/view/View;->setFocusable(Z)V
    const/4 v1, 0x1
    invoke-virtual {v0, v1}, Landroid/view/View;->setFocusableInTouchMode(Z)V
    invoke-virtual {v0}, Landroid/view/View;->requestFocus()Z
    invoke-virtual {v0, v2}, Landroid/view/ViewGroup;->removeView(Landroid/view/View;)V
    :done
    return-void
.end method
''')
    # Hardware Enter on a physical keyboard skips IME's action callback unless
    # the EditText forwards it to onEditorAction(IME_ACTION_NEXT = 5), which
    # sends chat or inserts '\n' in multi-line signs.
    # Up/Down arrows on multi-line signs move by logical '\n' lines because
    # CustomEditText is a single-line 1x1 view.
    editor = game / 'MainActivity$CustomEditText.smali'
    es = editor.read_text()
    if '.method public onKeyDown(' in es or '.method public onKeyUp(' in es:
        raise ValueError('CustomEditText already defines onKeyDown/onKeyUp')
    es = es.replace(
        '.field activity:Lcom/mojang/minecraftpe/MainActivity;',
        '.field activity:Lcom/mojang/minecraftpe/MainActivity;\n\n.field syncing:Z',
        1,
    )
    editor_action_start = es.index('.method public onEditorAction(I)V')
    editor_action_end = es.index('.end method', editor_action_start) + len('.end method')
    es = es[:editor_action_start] + '''.method public onEditorAction(I)V
    .locals 4
    and-int/lit16 v2, p1, 0xff
    const/4 v3, 0x5
    if-ne v2, v3, :not_next
    iget-object v2, p0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->activity:Lcom/mojang/minecraftpe/MainActivity;
    invoke-virtual {v2}, Lcom/mojang/minecraftpe/MainActivity;->nativeReturnKeyPressed()V
    iget-object v2, p0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->activity:Lcom/mojang/minecraftpe/MainActivity;
    iget-boolean v2, v2, Lcom/mojang/minecraftpe/MainActivity;->kbMultiLine:Z
    if-eqz v2, :single_line
    invoke-virtual {p0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getSelectionEnd()I
    move-result v0
    invoke-virtual {p0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/Object;->toString()Ljava/lang/String;
    move-result-object v1
    if-gez v0, :have_pos
    invoke-virtual {v1}, Ljava/lang/String;->length()I
    move-result v0
    :have_pos
    new-instance v2, Ljava/lang/StringBuilder;
    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V
    const/4 v3, 0x0
    invoke-virtual {v1, v3, v0}, Ljava/lang/String;->substring(II)Ljava/lang/String;
    move-result-object v3
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v2
    const-string v3, "\\n"
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v2
    invoke-virtual {v1, v0}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v3
    invoke-virtual {v2, v3}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v2
    invoke-virtual {p0, v2}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setText(Ljava/lang/CharSequence;)V
    add-int/lit8 v2, v0, 0x1
    invoke-virtual {p0, v2}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setSelection(I)V
    :done_next
    return-void
    :single_line
    iget-object v2, p0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->activity:Lcom/mojang/minecraftpe/MainActivity;
    const-string v3, "\\n"
    invoke-virtual {v2, v3}, Lcom/mojang/minecraftpe/MainActivity;->nativeTypeCharacter(Ljava/lang/String;)V
    return-void
    :not_next
    invoke-super {p0, p1}, Landroid/widget/EditText;->onEditorAction(I)V
    return-void
.end method''' + es[editor_action_end:]
    sel_changed_start = es.index('.method protected onSelectionChanged(II)V')
    sel_changed_end = es.index('.end method', sel_changed_start) + len('.end method')
    es = es[:sel_changed_start] + '''.method public static caretOffset(Ljava/lang/CharSequence;I)I
    .locals 5
    const/4 v0, 0x0
    if-eqz p0, :done
    if-gtz p1, :check_len
    return v0
    :check_len
    invoke-interface {p0}, Ljava/lang/CharSequence;->length()I
    move-result v1
    if-le p1, v1, :find_line_init
    move p1, v1
    :find_line_init
    add-int/lit8 v4, p1, -0x1
    const/16 v3, 0xa
    :find_line
    if-ltz v4, :no_prev_line
    invoke-interface {p0, v4}, Ljava/lang/CharSequence;->charAt(I)C
    move-result v2
    if-ne v2, v3, :find_line_dec
    add-int/lit8 v4, v4, 0x1
    goto :utf8_init
    :find_line_dec
    add-int/lit8 v4, v4, -0x1
    goto :find_line
    :no_prev_line
    const/4 v4, 0x0
    :utf8_init
    const/4 v1, 0x0
    :utf8_loop
    if-ge v1, v4, :cp_loop
    invoke-interface {p0, v1}, Ljava/lang/CharSequence;->charAt(I)C
    move-result v2
    const/16 v3, 0x80
    if-ge v2, v3, :utf8_2
    add-int/lit8 v0, v0, 0x1
    add-int/lit8 v1, v1, 0x1
    goto :utf8_loop
    :utf8_2
    const/16 v3, 0x800
    if-ge v2, v3, :utf8_4
    add-int/lit8 v0, v0, 0x2
    add-int/lit8 v1, v1, 0x1
    goto :utf8_loop
    :utf8_4
    const v3, 0xd800
    if-lt v2, v3, :utf8_3
    const v3, 0xdbff
    if-gt v2, v3, :utf8_3
    add-int/lit8 v3, v1, 0x1
    if-ge v3, v4, :utf8_3
    add-int/lit8 v0, v0, 0x4
    add-int/lit8 v1, v1, 0x2
    goto :utf8_loop
    :utf8_3
    add-int/lit8 v0, v0, 0x3
    add-int/lit8 v1, v1, 0x1
    goto :utf8_loop
    :cp_loop
    if-ge v1, p1, :done
    invoke-interface {p0, v1}, Ljava/lang/CharSequence;->charAt(I)C
    move-result v2
    const v3, 0xd800
    if-lt v2, v3, :cp_1
    const v3, 0xdbff
    if-gt v2, v3, :cp_1
    add-int/lit8 v3, v1, 0x1
    if-ge v3, p1, :cp_1
    invoke-interface {p0, v3}, Ljava/lang/CharSequence;->charAt(I)C
    move-result v2
    const v3, 0xdc00
    if-lt v2, v3, :cp_1
    const v3, 0xdfff
    if-gt v2, v3, :cp_1
    add-int/lit8 v0, v0, 0x1
    add-int/lit8 v1, v1, 0x2
    goto :cp_loop
    :cp_1
    add-int/lit8 v0, v0, 0x1
    add-int/lit8 v1, v1, 0x1
    goto :cp_loop
    :done
    return v0
.end method

.method protected onSelectionChanged(II)V
    .locals 2
    invoke-super {p0, p1, p2}, Landroid/widget/EditText;->onSelectionChanged(II)V
    iget-boolean v0, p0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->syncing:Z
    if-nez v0, :done
    iget-object v0, p0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->activity:Lcom/mojang/minecraftpe/MainActivity;
    if-eqz v0, :done
    invoke-virtual {p0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v1
    invoke-static {v1, p1}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->caretOffset(Ljava/lang/CharSequence;I)I
    move-result v1
    iput v1, v0, Lcom/mojang/minecraftpe/MainActivity;->kbCursorPos:I
    :done
    return-void
.end method''' + es[sel_changed_end:]
    editor.write_text(es + '''
.method private moveHorizontal(Z)V
    .locals 2
    invoke-virtual {p0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v0
    invoke-interface {v0}, Landroid/text/Editable;->length()I
    move-result v0
    invoke-virtual {p0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getSelectionEnd()I
    move-result v1
    if-gez v1, :pos_ok
    move v1, v0
    :pos_ok
    if-le v1, v0, :pos_clamped
    move v1, v0
    :pos_clamped
    if-nez p1, :move_right
    if-lez v1, :done
    add-int/lit8 v1, v1, -0x1
    invoke-virtual {p0, v1}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setSelection(I)V
    goto :done
    :move_right
    if-ge v1, v0, :done
    add-int/lit8 v1, v1, 0x1
    invoke-virtual {p0, v1}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setSelection(I)V
    :done
    return-void
.end method

.method private moveVertical(Z)V
    .locals 8
    invoke-virtual {p0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v0
    invoke-virtual {v0}, Ljava/lang/Object;->toString()Ljava/lang/String;
    move-result-object v0
    invoke-virtual {v0}, Ljava/lang/String;->length()I
    move-result v1
    invoke-virtual {p0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getSelectionEnd()I
    move-result v2
    if-gez v2, :pos_ok
    move v2, v1
    :pos_ok
    if-le v2, v1, :pos_clamped
    move v2, v1
    :pos_clamped
    const/16 v3, 0xa
    if-lez v2, :line_start_zero
    add-int/lit8 v4, v2, -0x1
    invoke-virtual {v0, v3, v4}, Ljava/lang/String;->lastIndexOf(II)I
    move-result v4
    add-int/lit8 v4, v4, 0x1
    goto :have_line_start
    :line_start_zero
    const/4 v4, 0x0
    :have_line_start
    sub-int v5, v2, v4
    if-nez p1, :move_down
    if-nez v4, :prev_line
    const/4 v0, 0x0
    goto :set_sel
    :prev_line
    add-int/lit8 v6, v4, -0x1
    if-lez v6, :prev_start_zero
    add-int/lit8 v7, v6, -0x1
    invoke-virtual {v0, v3, v7}, Ljava/lang/String;->lastIndexOf(II)I
    move-result v7
    add-int/lit8 v7, v7, 0x1
    goto :have_prev_start
    :prev_start_zero
    const/4 v7, 0x0
    :have_prev_start
    sub-int v6, v6, v7
    if-le v5, v6, :prev_col_ok
    move v5, v6
    :prev_col_ok
    add-int v0, v7, v5
    goto :set_sel
    :move_down
    invoke-virtual {v0, v3, v2}, Ljava/lang/String;->indexOf(II)I
    move-result v6
    if-gez v6, :next_line
    move v0, v1
    goto :set_sel
    :next_line
    add-int/lit8 v6, v6, 0x1
    invoke-virtual {v0, v3, v6}, Ljava/lang/String;->indexOf(II)I
    move-result v7
    if-gez v7, :have_next_end
    move v7, v1
    :have_next_end
    sub-int v7, v7, v6
    if-le v5, v7, :next_col_ok
    move v5, v7
    :next_col_ok
    add-int v0, v6, v5
    :set_sel
    invoke-virtual {p0, v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setSelection(I)V
    return-void
.end method

.method public onKeyDown(ILandroid/view/KeyEvent;)Z
    .locals 1
    const/16 v0, 0x42
    if-eq p1, v0, :enter
    const/16 v0, 0xa0
    if-eq p1, v0, :enter
    const/16 v0, 0x13
    if-eq p1, v0, :dpad_up
    const/16 v0, 0x14
    if-eq p1, v0, :dpad_down
    const/16 v0, 0x15
    if-eq p1, v0, :dpad_left
    const/16 v0, 0x16
    if-eq p1, v0, :dpad_right
    invoke-super {p0, p1, p2}, Landroid/widget/EditText;->onKeyDown(ILandroid/view/KeyEvent;)Z
    move-result v0
    return v0
    :enter
    invoke-virtual {p2}, Landroid/view/KeyEvent;->getRepeatCount()I
    move-result v0
    if-nez v0, :consumed
    const/4 v0, 0x5
    invoke-virtual {p0, v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->onEditorAction(I)V
    :consumed
    const/4 v0, 0x1
    return v0
    :dpad_up
    iget-object v0, p0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->activity:Lcom/mojang/minecraftpe/MainActivity;
    if-eqz v0, :consumed
    iget-boolean v0, v0, Lcom/mojang/minecraftpe/MainActivity;->kbMultiLine:Z
    if-eqz v0, :consumed
    const/4 v0, 0x0
    invoke-direct {p0, v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->moveVertical(Z)V
    goto :consumed
    :dpad_down
    iget-object v0, p0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->activity:Lcom/mojang/minecraftpe/MainActivity;
    if-eqz v0, :consumed
    iget-boolean v0, v0, Lcom/mojang/minecraftpe/MainActivity;->kbMultiLine:Z
    if-eqz v0, :consumed
    const/4 v0, 0x1
    invoke-direct {p0, v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->moveVertical(Z)V
    goto :consumed
    :dpad_left
    const/4 v0, 0x0
    invoke-direct {p0, v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->moveHorizontal(Z)V
    goto :consumed
    :dpad_right
    const/4 v0, 0x1
    invoke-direct {p0, v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->moveHorizontal(Z)V
    goto :consumed
.end method

.method public onKeyUp(ILandroid/view/KeyEvent;)Z
    .locals 1
    const/16 v0, 0x42
    if-eq p1, v0, :enter
    const/16 v0, 0xa0
    if-eq p1, v0, :enter
    const/16 v0, 0x13
    if-eq p1, v0, :enter
    const/16 v0, 0x14
    if-eq p1, v0, :enter
    const/16 v0, 0x15
    if-eq p1, v0, :enter
    const/16 v0, 0x16
    if-eq p1, v0, :enter
    invoke-super {p0, p1, p2}, Landroid/widget/EditText;->onKeyUp(ILandroid/view/KeyEvent;)Z
    move-result v0
    return v0
    :enter
    const/4 v0, 0x1
    return v0
.end method
''')
    # Guard updateTextboxText against re-firing TextWatcher back into
    # nativeSetTextboxText (which appends '\n' when given a '\n'-terminated
    # string, creating a 60 FPS loop on multi-line signs).
    update_tb = game / 'MainActivity$7.smali'
    us = update_tb.read_text()
    start = us.index('.method public run()V')
    update_tb.write_text(us[:start] + '''.method public run()V
    .locals 4
    iget-object v0, p0, Lcom/mojang/minecraftpe/MainActivity$7;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    iget-object v0, v0, Lcom/mojang/minecraftpe/MainActivity;->keyboardInput:Lcom/mojang/minecraftpe/MainActivity$CustomEditText;
    if-nez v0, :have_view
    return-void
    :have_view
    iget-object v1, p0, Lcom/mojang/minecraftpe/MainActivity$7;->val$text:Ljava/lang/String;
    if-nez v1, :have_text
    const-string v1, ""
    :have_text
    invoke-virtual {v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/Object;->toString()Ljava/lang/String;
    move-result-object v2
    invoke-virtual {v1, v2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :apply
    return-void
    :apply
    const/4 v2, 0x1
    iput-boolean v2, v0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->syncing:Z
    const/4 v2, 0x0
    :try_sync_start
    invoke-virtual {v0, v1}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setText(Ljava/lang/CharSequence;)V
    invoke-virtual {v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v3
    invoke-interface {v3}, Landroid/text/Editable;->length()I
    move-result v3
    invoke-virtual {v0, v3}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->setSelection(I)V
    :try_sync_end
    .catchall {:try_sync_start .. :try_sync_end} :sync_finally
    iput-boolean v2, v0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->syncing:Z
    invoke-virtual {v0}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v1
    invoke-static {v1, v3}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->caretOffset(Ljava/lang/CharSequence;I)I
    move-result v3
    iget-object v1, p0, Lcom/mojang/minecraftpe/MainActivity$7;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    iput v3, v1, Lcom/mojang/minecraftpe/MainActivity;->kbCursorPos:I
    return-void
    :sync_finally
    move-exception v1
    iput-boolean v2, v0, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->syncing:Z
    throw v1
.end method
''')
    # In onTextChanged, skip programmatic syncs and guard against Mojang's
    # nativeSetTextboxText bug (trailing '\n' is treated as "append newline").
    watcher = game / 'MainActivity$5$1.smali'
    ws = watcher.read_text()
    wstart = ws.index('.method public onTextChanged(Ljava/lang/CharSequence;III)V')
    watcher.write_text(ws[:wstart] + '''.method public onTextChanged(Ljava/lang/CharSequence;III)V
    .locals 6
    iget-object v0, p0, Lcom/mojang/minecraftpe/MainActivity$5$1;->this$1:Lcom/mojang/minecraftpe/MainActivity$5;
    iget-object v0, v0, Lcom/mojang/minecraftpe/MainActivity$5;->this$0:Lcom/mojang/minecraftpe/MainActivity;
    iget-object v1, v0, Lcom/mojang/minecraftpe/MainActivity;->keyboardInput:Lcom/mojang/minecraftpe/MainActivity$CustomEditText;
    if-eqz v1, :done
    iget-boolean v2, v1, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->syncing:Z
    if-nez v2, :done
    invoke-virtual {v1}, Lcom/mojang/minecraftpe/MainActivity$CustomEditText;->getText()Landroid/text/Editable;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/Object;->toString()Ljava/lang/String;
    move-result-object v2
    const-string v3, "\\n"
    invoke-virtual {v2, v3}, Ljava/lang/String;->endsWith(Ljava/lang/String;)Z
    move-result v3
    if-eqz v3, :send_text
    if-le p3, p4, :check_append
    invoke-virtual {v2}, Ljava/lang/String;->length()I
    move-result v3
    if-ne p2, v3, :strip_trailing
    sub-int v3, p3, p4
    const-string v4, "\\u0008"
    :del_loop
    if-lez v3, :done
    invoke-virtual {v0, v4}, Lcom/mojang/minecraftpe/MainActivity;->nativeTypeCharacter(Ljava/lang/String;)V
    add-int/lit8 v3, v3, -0x1
    goto :del_loop
    :check_append
    if-le p4, p3, :strip_trailing
    add-int v3, p2, p4
    invoke-virtual {v2}, Ljava/lang/String;->length()I
    move-result v4
    if-ne v3, v4, :strip_trailing
    goto :send_text
    :strip_trailing
    invoke-virtual {v2}, Ljava/lang/String;->length()I
    move-result v3
    const/16 v4, 0xa
    :trim_loop
    if-lez v3, :trim_done
    add-int/lit8 v5, v3, -0x1
    invoke-virtual {v2, v5}, Ljava/lang/String;->charAt(I)C
    move-result v5
    if-ne v5, v4, :trim_done
    add-int/lit8 v3, v3, -0x1
    goto :trim_loop
    :trim_done
    const/4 v4, 0x0
    invoke-virtual {v2, v4, v3}, Ljava/lang/String;->substring(II)Ljava/lang/String;
    move-result-object v2
    :send_text
    invoke-virtual {v0, v2}, Lcom/mojang/minecraftpe/MainActivity;->nativeSetTextboxText(Ljava/lang/String;)V
    :done
    return-void
.end method
''')


def modern_loader(path):
    # Android 7+ returns opaque dlopen handles. For each TML LibraryInfo,
    # use the recorded first and last LibraryMemMap to derive the image span.
    # getSymbol consults the same bounds for GOT, GOT.PLT and DATA.REL.RO.
    data = bytearray(path.read_bytes())
    if hashlib.sha256(data).hexdigest() != '6a151626d39125db121716b36db69949d9328d95292f518eefc6e9132b499804':
        raise ValueError('Unexpected Toolbox 4.3 loader')
    def write(position, thumb):
        code = bytes.fromhex(thumb)
        data[position:position + len(code)] = code
    # r1 = LibraryInfo, r6 = maps.back().end
    write(0x15c78, 'a968 4846 4b6a 083b 1e68')
    # r2 = maps.front().start, r3 and r8 = end - start
    write(0x15c86, '0146 a868 026a 1268 b31a 9846 8468')
    write(0x15c9a, 'c468')
    for offset in (0x15cb4, 0x15cda):
        write(offset, '326a 1268')
        write(offset + 6, '4346 00bf')
    path.write_bytes(data)


def assemble_game(enable_desktop=True):
    # One dex, one NativeActivity. No dynamic ClassLoader replacement, ad
    # callbacks, Fabric, or second activity to cover a hosted game window.
    manifest = (PATCH / 'game_manifest.xml').read_text().replace('local.mcpe114.toolbox', PACKAGE)
    (SRC / 'AndroidManifest.xml').write_text(manifest)
    meta = SRC / 'apktool.yml'
    replace(meta, 'minSdkVersion: 15', 'minSdkVersion: 17')
    replace(meta, 'targetSdkVersion: 23', 'targetSdkVersion: 28')
    replace(meta, 'versionCode: 54', 'versionCode: 871010454')
    replace(meta, 'versionName: 4.3', 'versionName: 1.1.4.51')
    for res in (SRC / 'res').iterdir():
        if not res.name.startswith('mipmap-'):
            shutil.rmtree(res)
    shutil.rmtree(SRC / 'unknown')
    java = SRC / 'smali'
    shutil.rmtree(java / 'android')
    shutil.rmtree(java / 'com')
    shutil.rmtree(java / 'io/fabric')
    tb = java / 'io/mrarm/mctoolbox'
    shutil.rmtree(tb / 'pat')
    for item in [*tb.glob('*.smali'), *(tb / 'launcher').glob('*.smali')]:
        if item.name not in ('LauncherInterfaceImpl.smali', 'CoreLoader$ActivityCreateCallback.smali',
                             'CoreLoader$LeaveWorldCallback.smali'):
            item.unlink()
    replace(tb / 'launcher/LauncherInterfaceImpl.smali',
            'invoke-static {p1, v0}, Landroid/support/v4/content/ContextCompat;->checkSelfPermission(Landroid/content/Context;Ljava/lang/String;)I',
            'invoke-virtual {p1, v0}, Landroid/content/Context;->checkCallingOrSelfPermission(Ljava/lang/String;)I')
    assets = SRC / 'assets'
    for unit, name in [('metal', '1.1/metal.apk'), ('xbl', 'generic/xbl-impl.apk'), ('tml', 'generic/tml/tml.apk')]:
        out = BUILD / (unit + 'apk')
        run('apktool', 'd', '-r', '-f', assets / name, '-o', out)
        shutil.copytree(out / 'smali', java, dirs_exist_ok=True)
    for file in (java / 'io/mrarm/xbl/XboxLoginActivity.smali', java / 'com/microsoft/xbox/idp/interop/Interop$2.smali'):
        file.write_text(file.read_text().replace('Landroid/support/v7/app/AppCompatActivity;', 'Landroid/app/Activity;')
                        .replace('Landroid/support/v7/app/AlertDialog', 'Landroid/app/AlertDialog'))
    game = java / 'com/mojang/minecraftpe'
    replace(game / 'MainActivity.smali', '    .line 83\n    new-instance v2, Ljava/lang/ref/WeakReference;',
            '    invoke-static {p0}, Lio/mrarm/mctoolbox/launcher/Bootstrap;->start(Landroid/app/Activity;)V\n'
            '    new-instance v2, Ljava/lang/ref/WeakReference;')
    if enable_desktop:
        fix_ime(game)
    activity = game / 'MainActivity.smali'
    # Keep MC's JNI callback and its in-game switch. Modern Android needs
    # an explicit touch effect attributed to the activity owning the display.
    if enable_desktop:
        replace(activity, '.field kbCursorPos:I\n', '.field kbCursorPos:I\n\n.field volatile kbMultiLine:Z\n')
    s = activity.read_text()
    body = s.index('\n', s.index('.method public vibrate(I)V'))
    activity.write_text(s[:body] + '''
    .locals 0
    invoke-static {p0, p1}, Lcom/mojang/minecraftpe/Haptics;->pulse(Landroid/app/Activity;I)V
    return-void
''' + s[s.index('.end method', body):])
    shutil.copyfile(PATCH / 'Haptics.smali', game / 'Haptics.smali')
    if enable_desktop:
        activity.write_text(activity.read_text() + """
.method public setKeyboardMultiLine(Z)V
    .locals 0
    iput-boolean p1, p0, Lcom/mojang/minecraftpe/MainActivity;->kbMultiLine:Z
    return-void
.end method

.method public desktopCapture(Z)V
    .locals 2
    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I
    const/16 v1, 0x1a
    if-lt v0, v1, :done
    new-instance v0, Lcom/mojang/minecraftpe/Capture;
    invoke-direct {v0,p0,p1}, Lcom/mojang/minecraftpe/Capture;-><init>(Landroid/app/Activity;Z)V
    invoke-virtual {p0,v0}, Landroid/app/Activity;->runOnUiThread(Ljava/lang/Runnable;)V
    :done
    return-void
.end method
""")
        shutil.copyfile(PATCH / 'Capture.smali', game / 'Capture.smali')

    # Version 871010451 selects generic + 1.1.3. Retain the gameplay modules.
    if enable_desktop:
        desktop_controls()
    mods = []
    for folder in ('generic', '1.1.3'):
        mods.extend(json.loads((assets / folder / 'config.json').read_text())['mods'])
    mods = [m for m in mods if m not in ('1.0/mods/android-ad', 'generic/mods/crashlyticslog')]
    calls = '\n'.join(f'    const-string v6, "{m}"\n'
                      '    invoke-virtual {v5, v6}, Lio/mrarm/mctoolbox/tml/TMLModList;->addModFromAssets(Ljava/lang/String;)V'
                      for m in mods)
    (tb / 'launcher/Bootstrap.smali').write_text((PATCH / 'Bootstrap.smali').read_text().replace('    # MOD_LIST', calls))
    lib = SRC / 'lib' / ABI
    shutil.copyfile(assets / 'generic/tml' / ABI / 'libmodloader.so', lib / 'libmodloader.so')
    modern_loader(lib / 'libmodloader.so')
    for file in lib.glob('*.so'):
        if file.name not in ('libminecraftpe.so', 'libfmod.so', 'libmodloader.so'):
            file.unlink()
    used = {assets / m for m in mods}
    for mod in list(assets.glob('*/mods/*')):
        if mod not in used:
            shutil.rmtree(mod)
    for item in list(assets.iterdir()):
        if item.is_file():
            item.unlink()
        elif item.name == '1.0':
            shutil.rmtree(item)
        else:
            for part in item.iterdir():
                if part.name != 'mods':
                    shutil.rmtree(part) if part.is_dir() else part.unlink()
    for mod in used:
        if not (mod / 'package.yaml').is_file():
            raise ValueError(mod)
        # Several original modules use libgnustl_shared but did not declare
        # it. Loading tbmenu as a desktop dependency exposes this ordering bug.
        if mod.name in ('tbxray', 'tbminimap', 'tbtreecapitator', 'tbarmorhud', 'tbdamageindicators'):
            replace(mod / 'package.yaml', 'code:\n', "dependencies: ['gnustl:4.9']\ncode:\n")
    fix_save_paths()
    # Ensure DT_SONAME is set to libminecraftpe.so before the Android or
    # Throwback32 linker maps the game (uses verified fast path for 1.1.4.51
    # and dynamic ELF32 patching for other subversions).
    patch_soname(lib / 'libminecraftpe.so')


def fix_save_paths():
    # Toolbox's ARMv7 path adapter redirects MC's default private root to the
    # original Toolbox ID. Its second string is the directory for options.txt.
    path = SRC / ASSET_PATCH
    data = bytearray(path.read_bytes())
    if hashlib.sha256(data).hexdigest() != 'bd0c730d66432cb1e4c57c109169dc01fa3247b83927b29d638560a3c002e8b0':
        raise ValueError('Unexpected Toolbox ARMv7 path adapter')
    root = f'/data/data/{PACKAGE}/'.encode()
    options = root + b'games/com.mojang/minecraftpe/\0'
    original = b'/data/data/com.mojang.minecraftpe/\0'
    # Share the options path prefix for std::string::assign(root, length).
    # Keep the original comparison string in the same .rodata block.
    base, compare, end = 0x278c, 0x27cc, 0x280c
    if len(options) > compare - base:
        raise ValueError('Package name too long for the path adapter')
    data[base:end] = options.ljust(compare - base, b'\0') + original.ljust(end - compare, b'\0')
    # Thumb PC-relative literals for FilePathManager::setRootPath and its constructor.
    for table, pc, length_at in [(0x1878, 0x17a2, 0x17ae), (0x1980, 0x18a2, 0x18b0)]:
        struct.pack_into('<I', data, table, compare - pc)
        assign_pc = length_at + 2 + 4
        struct.pack_into('<I', data, table + 8, base - assign_pc)
        data[length_at] = len(root)
    path.write_bytes(data)


def desktop_controls():
    # Compile a freestanding 32-bit TML plugin using the supplied game libraries.
    mod = SRC / 'assets/1.1.3/mods/desktop'
    lib = mod / 'native' / ABI
    lib.mkdir(parents=True, exist_ok=True)
    (mod / 'package.yaml').write_text("""code:
- {name: desktop, type: native}
dependencies: ['tbmenu:1.0']
id: desktop
name: Desktop controls
version: '1.2'
""")
    config = SRC / 'assets/1.1.3/config.json'
    data = json.loads(config.read_text())
    if '1.1.3/mods/desktop' not in data['mods']:
        data['mods'].append('1.1.3/mods/desktop')
        config.write_text(json.dumps(data, indent=2))
    jni = Path(shutil.which('javac')).resolve().parents[1] / 'include'
    # The JDK JNI declarations include stdio.h without using any of its types.
    headers = BUILD / 'headers'
    headers.mkdir(exist_ok=True)
    (headers / 'stdio.h').write_text('')
    run('clang', '--target=armv7a-linux-androideabi17', '-march=armv7-a', '-mthumb',
        '-mfpu=vfpv3-d16', '-mfloat-abi=softfp', '-ffreestanding', '-fPIC', '-O2',
        '-Wall', '-Wextra', '-Werror', '-shared', '-nostdlib', '-fuse-ld=lld',
        '-I', headers, '-I', jni, '-I', jni / 'linux', PATCH / 'desktop.c',
        '-Wl,-soname,libdesktop.so,--hash-style=both,-z,now,-z,relro',
        '-L', SRC / 'lib' / ABI, '-L', SRC / 'assets/generic/tml' / ABI,
        '-L', SRC / 'assets/1.1.3/mods/tbmenu/native' / ABI,
        '-lminecraftpe', '-lmodloader', '-ltbmenu', '-o', lib / 'libdesktop.so')


def merge(enable_desktop=True):
    with ZipFile(MC) as mc:
        for icon in (SRC / 'res').glob('mipmap-*/ic_launcher.png'):
            src = 'res/' + icon.parent.name.replace('mipmap-', 'drawable-') + '/icon.png'
            icon.write_bytes(mc.read(src))
        shutil.rmtree(SRC / 'lib/x86')
        for directory in list((SRC / 'assets').rglob('x86')):
            shutil.rmtree(directory)
        for lib in ['libminecraftpe.so', 'libfmod.so']:
            name = f'lib/{ABI}/{lib}'
            (SRC / name).write_bytes(mc.read(name))
        assemble_game(enable_desktop=enable_desktop)
        launcher = BUILD / 'launcher.apk'
        run('apktool', 'b', SRC, '-o', launcher)
        apk = BUILD / 'unsigned.apk'
        # Preserve compression methods used by the original game's AssetManager.
        with ZipFile(launcher) as source, ZipFile(apk, 'w') as dest:
            for item in source.infolist():
                dest.writestr(item, source.read(item))
            for item in mc.infolist():
                if item.filename.startswith('assets/'):
                    if item.filename in dest.NameToInfo:
                        raise ValueError(f'Duplicate asset {item.filename}')
                    dest.writestr(item, mc.read(item))
        return apk


def finalize(apk, out=OUT):
    run('zipalign', '-f', '-p', '4', apk, out)
    run('zipalign', '-c', '-p', '4', out)


def armv7_target(merge_toolbox=True):
    return (OUT, PACKAGE) if merge_toolbox else (VANILLA_OUT, VANILLA_PACKAGE)


def patch_soname(elf):
    data = bytearray(elf.read_bytes())
    # Fast path: verified MCPE 1.1.4.51 ARMv7 build.
    if hashlib.sha256(data).hexdigest() == '6ba85cce400720aa167ce2bb96073dac5223eebabc3589b1b5f46ddf66d46389':
        data[2689590:2689608] = b'libminecraftpe.so\0'
        struct.pack_into('<II', data, 37731940, 14, 0x19898e)
        if hashlib.sha256(data).hexdigest() != '065b0df1860494b206a5692e1f435d42032b46239ffe2de5ef3c0b4dc9ccb4e1':
            raise ValueError('Mismatch with Toolbox SONAME output')
        elf.write_bytes(data)
        return

    # Generic ELF32 path for other MCPE 1.1.x subversions.
    soname = b'libminecraftpe.so'
    soname_z = soname + b'\0'
    if len(data) >= 52 and data[:4] == b'\x7fELF' and data[4] == 1 and data[5] == 1:
        e_shoff = struct.unpack_from('<I', data, 32)[0]
        e_shentsize, e_shnum = struct.unpack_from('<HH', data, 46)
        dyn_sec = None
        sections = []
        for i in range(e_shnum):
            off = e_shoff + i * e_shentsize
            if off + 40 > len(data):
                break
            sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, sh_link = struct.unpack_from('<7I', data, off)
            sections.append((sh_type, sh_offset, sh_size, sh_link))
            if sh_type == 6:  # SHT_DYNAMIC
                dyn_sec = (sh_offset, sh_size, sh_link)
        if dyn_sec is not None:
            dyn_off, dyn_sz, dyn_link = dyn_sec
            if 0 <= dyn_link < len(sections):
                _, str_off, str_sz, _ = sections[dyn_link]
                strtab = bytes(data[str_off:str_off + str_sz])
                null_slots = []
                for p in range(dyn_off, dyn_off + dyn_sz - 7, 8):
                    tag, val = struct.unpack_from('<iI', data, p)
                    if tag == 14:  # DT_SONAME
                        end = strtab.find(b'\0', val)
                        cur = strtab[val:end] if end != -1 else strtab[val:]
                        if cur == soname:
                            return
                    elif tag == 0:  # DT_NULL
                        null_slots.append(p)
                soname_off = strtab.find(soname_z)
                if soname_off == -1:
                    pad_start = len(strtab.rstrip(b'\0')) + 1
                    if pad_start + len(soname_z) <= len(strtab):
                        data[str_off + pad_start:str_off + pad_start + len(soname_z)] = soname_z
                        soname_off = pad_start
                if soname_off != -1 and len(null_slots) >= 2:
                    struct.pack_into('<iI', data, null_slots[0], 14, soname_off)
                    elf.write_bytes(data)
                    print(f'Warning: patched DT_SONAME dynamically for untested {elf.name} build.')
                    return

    patchelf = shutil.which('patchelf')
    if patchelf:
        run(patchelf, '--set-soname', 'libminecraftpe.so', elf)
        print(f'Warning: set DT_SONAME via patchelf for untested {elf.name} build.')
        return

    print(f'Warning: could not update DT_SONAME on untested {elf.name}; continuing anyway.')


def _build_stub(stubs_dir, soname, body):
    c_file = stubs_dir / f'{soname}.c'
    so_file = stubs_dir / soname
    c_file.write_text(body)
    run('clang', '--target=armv7a-linux-androideabi17', '-march=armv7-a', '-mthumb',
        '-mfpu=vfpv3-d16', '-mfloat-abi=softfp', '-ffreestanding', '-fPIC', '-shared',
        '-nostdlib', '-fuse-ld=lld', f'-Wl,-soname,{soname}', c_file, '-o', so_file)


def standalone_desktop_controls(vanilla_dir):
    lib_dir = vanilla_dir / 'lib' / ABI
    lib_dir.mkdir(parents=True, exist_ok=True)
    stubs = BUILD / 'stubs'
    stubs.mkdir(parents=True, exist_ok=True)
    headers = BUILD / 'headers'
    headers.mkdir(parents=True, exist_ok=True)
    (headers / 'stdio.h').write_text('')
    jni = Path(shutil.which('javac')).resolve().parents[1] / 'include'

    _build_stub(stubs, 'libandroid.so', '\n'.join(f'void {s}(void) {{}}' for s in [
        'AInputEvent_getType', 'AInputEvent_getSource',
        'AKeyEvent_getKeyCode', 'AKeyEvent_getAction', 'AKeyEvent_getMetaState', 'AKeyEvent_getRepeatCount',
        'AMotionEvent_getAction', 'AMotionEvent_getButtonState', 'AMotionEvent_getEdgeFlags',
        'AMotionEvent_getAxisValue', 'AMotionEvent_getX', 'AMotionEvent_getY',
        'AMotionEvent_getHistorySize', 'AMotionEvent_getHistoricalX',
        'AMotionEvent_getHistoricalY', 'AMotionEvent_getHistoricalAxisValue',
    ]) + '\n')
    _build_stub(stubs, 'liblog.so', 'void __android_log_print(void) {}\n')
    _build_stub(stubs, 'libdl.so', 'void dladdr(void) {}\n')
    _build_stub(stubs, 'libc.so', 'unsigned long __stack_chk_guard = 0;\nvoid __stack_chk_fail(void) {}\nvoid mprotect(void) {}\nvoid dl_iterate_phdr(void) {}\n')

    run('clang', '--target=armv7a-linux-androideabi17', '-march=armv7-a', '-mthumb',
        '-mfpu=vfpv3-d16', '-mfloat-abi=softfp', '-ffreestanding', '-fPIC', '-O2',
        '-DSTANDALONE_MC', '-Wall', '-Wextra', '-Werror', '-shared', '-nostdlib', '-fuse-ld=lld',
        '-I', headers, '-I', jni, '-I', jni / 'linux', PATCH / 'desktop.c',
        '-Wl,-soname,libdesktop.so,--hash-style=both,-z,now,-z,relro',
        '-L', stubs,
        '-landroid', '-llog', '-ldl', '-lc',
        '-o', lib_dir / 'libdesktop.so')


def build_vanilla(enable_desktop=True):
    if not MC.is_file():
        raise FileNotFoundError(
            f'Missing MCPE 1.1.4.51 APK at {MC}. Place your own legally owned MC.apk in {ROOT} or set MC_APK=/path/to/MC.apk.')
    BUILD.mkdir(exist_ok=True)
    vanilla = BUILD / 'vanilla'
    run('apktool', 'd', '-f', MC, '-o', vanilla)

    manifest_path = vanilla / 'AndroidManifest.xml'
    manifest = manifest_path.read_text()
    manifest = re.sub(r'package="[^"]+"', f'package="{VANILLA_PACKAGE}"', manifest, count=1)
    if 'android.permission.VIBRATE' not in manifest:
        manifest = manifest.replace(
            '<application',
            '<uses-permission android:name="android.permission.VIBRATE"/>\n    <application',
            1,
        )
    if 'android:extractNativeLibs=' not in manifest:
        manifest = manifest.replace('<application ', '<application android:extractNativeLibs="true" ', 1)
    manifest_path.write_text(manifest)

    game = vanilla / 'smali/com/mojang/minecraftpe'
    activity = game / 'MainActivity.smali'
    s = activity.read_text()
    body = s.index('\n', s.index('.method public vibrate(I)V'))
    s = (s[:body] + '''
    .locals 0
    invoke-static {p0, p1}, Lcom/mojang/minecraftpe/Haptics;->pulse(Landroid/app/Activity;I)V
    return-void
''' + s[s.index('.end method', body):])
    shutil.copyfile(PATCH / 'Haptics.smali', game / 'Haptics.smali')

    if enable_desktop:
        standalone_desktop_controls(vanilla)

        on_create_anchor = '    invoke-super {p0, p1}, Landroid/app/NativeActivity;->onCreate(Landroid/os/Bundle;)V'
        if s.count(on_create_anchor) != 1:
            raise ValueError('Unexpected vanilla MainActivity.onCreate anchor')
        s = s.replace(
            on_create_anchor,
            '    const-string v0, "minecraftpe"\n'
            '    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V\n'
            '    const-string v0, "desktop"\n'
            '    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V\n'
            + on_create_anchor,
            1,
        )

        # Replace getCursorPosition() with hybrid UTF-8-bytes/codepoints caretOffset.
        cur_start = s.index('.method public getCursorPosition()I')
        cur_end = s.index('.end method', cur_start) + len('.end method')
        s = s[:cur_start] + '''.method public getCursorPosition()I
    .locals 2
    iget-object v0, p0, Lcom/mojang/minecraftpe/MainActivity;->mHiddenTextInputDialog:Landroid/widget/PopupWindow;
    if-eqz v0, :none
    iget-object v0, p0, Lcom/mojang/minecraftpe/MainActivity;->textInputWidget:Lcom/mojang/minecraftpe/TextInputProxyEditTextbox;
    if-eqz v0, :none
    invoke-virtual {v0}, Lcom/mojang/minecraftpe/TextInputProxyEditTextbox;->getSelectionStart()I
    move-result v1
    if-ltz v1, :raw
    invoke-virtual {v0}, Lcom/mojang/minecraftpe/TextInputProxyEditTextbox;->getText()Landroid/text/Editable;
    move-result-object v0
    invoke-static {v0, v1}, Lcom/mojang/minecraftpe/Caret;->caretOffset(Ljava/lang/CharSequence;I)I
    move-result v0
    return v0
    :raw
    return v1
    :none
    const/4 v0, -0x1
    return v0
.end method''' + s[cur_end:]

        if '.field volatile kbMultiLine:Z' not in s:
            s = s.replace('# instance fields\n', '# instance fields\n\n.field volatile kbMultiLine:Z\n', 1)
        s += """
.method public setKeyboardMultiLine(Z)V
    .locals 0
    iput-boolean p1, p0, Lcom/mojang/minecraftpe/MainActivity;->kbMultiLine:Z
    return-void
.end method

.method public desktopCapture(Z)V
    .locals 2
    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I
    const/16 v1, 0x1a
    if-lt v0, v1, :done
    new-instance v0, Lcom/mojang/minecraftpe/Capture;
    invoke-direct {v0,p0,p1}, Lcom/mojang/minecraftpe/Capture;-><init>(Landroid/app/Activity;Z)V
    invoke-virtual {p0,v0}, Landroid/app/Activity;->runOnUiThread(Ljava/lang/Runnable;)V
    :done
    return-void
.end method
"""
        shutil.copyfile(PATCH / 'Capture.smali', game / 'Capture.smali')
        shutil.copyfile(PATCH / 'Caret.smali', game / 'Caret.smali')

    activity.write_text(s)

    launcher = BUILD / 'vanilla-base.apk'
    run('apktool', 'b', vanilla, '-o', launcher)
    apk = BUILD / 'vanilla-unsigned.apk'
    with ZipFile(MC) as mc, ZipFile(launcher) as source, ZipFile(apk, 'w') as dest:
        for item in source.infolist():
            if not item.filename.startswith('assets/'):
                dest.writestr(item, source.read(item))
        for item in mc.infolist():
            if item.filename.startswith('assets/'):
                dest.writestr(item, mc.read(item))
    finalize(apk, VANILLA_OUT)
    print(VANILLA_OUT, hashlib.sha256(VANILLA_OUT.read_bytes()).hexdigest())


def build_armv7(merge_toolbox=True, enable_desktop=True):
    if not merge_toolbox:
        build_vanilla(enable_desktop=enable_desktop)
        return
    if not MC.is_file():
        raise FileNotFoundError(
            f'Missing MCPE 1.1.4.51 APK at {MC}. Place your own legally owned MC.apk in {ROOT} or set MC_APK=/path/to/MC.apk.')
    if not TB.is_file():
        raise FileNotFoundError(
            f'Missing Toolbox 4.3 APK at {TB}. Place your own Toolbox.apk in {ROOT} or set TOOLBOX_APK=/path/to/Toolbox.apk.')
    BUILD.mkdir(exist_ok=True)
    run('apktool', 'd', '-f', TB, '-o', SRC)
    finalize(merge(enable_desktop=enable_desktop))
    print(OUT, hashlib.sha256(OUT.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description='Patch MCPE 1.1.4.51 (optionally merging Toolbox 4.3)')
    parser.add_argument('--no-toolbox', action='store_true', help='Patch vanilla MC.apk without Toolbox')
    parser.add_argument('--no-desktop', action='store_true',
                        help='Skip desktop keyboard/mouse and IME patches')
    args = parser.parse_args()
    build_armv7(merge_toolbox=not args.no_toolbox, enable_desktop=not args.no_desktop)


if __name__ == '__main__':
    main()
