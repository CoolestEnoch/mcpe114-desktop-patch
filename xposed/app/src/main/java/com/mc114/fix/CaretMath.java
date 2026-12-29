// SPDX-License-Identifier: GPL-3.0-or-later
package com.mc114.fix;

import android.text.Editable;
import android.widget.EditText;

/**
 * Exact caret offset and multi-line cursor navigation helpers for MCPE 1.1.4.51.
 *
 * MCPE 1.1.4.51 advances previous '\n'-delimited lines by UTF-8 byte length
 * in MinecraftUIRenderContext::_renderTextAligned, while Font::_makeTextObject
 * counts Unicode codepoints inside the current line.
 */
final class CaretMath {
    private CaretMath() {}

    static int caretOffset(CharSequence s, int charEnd) {
        if (s == null || charEnd <= 0) return 0;
        int len = s.length();
        if (charEnd > len) charEnd = len;

        int lineStart = 0;
        for (int i = charEnd - 1; i >= 0; i--) {
            if (s.charAt(i) == '\n') {
                lineStart = i + 1;
                break;
            }
        }

        int offset = 0;
        int i = 0;
        while (i < lineStart) {
            char c = s.charAt(i);
            if (c < 0x80) {
                offset += 1;
                i += 1;
            } else if (c < 0x800) {
                offset += 2;
                i += 1;
            } else if (c >= 0xD800 && c <= 0xDBFF && i + 1 < lineStart) {
                char lo = s.charAt(i + 1);
                if (lo >= 0xDC00 && lo <= 0xDFFF) {
                    offset += 4;
                    i += 2;
                } else {
                    offset += 3;
                    i += 1;
                }
            } else {
                offset += 3;
                i += 1;
            }
        }

        while (i < charEnd) {
            char c = s.charAt(i);
            if (c >= 0xD800 && c <= 0xDBFF && i + 1 < charEnd) {
                char lo = s.charAt(i + 1);
                if (lo >= 0xDC00 && lo <= 0xDFFF) {
                    offset += 1;
                    i += 2;
                    continue;
                }
            }
            offset += 1;
            i += 1;
        }
        return offset;
    }

    static boolean moveHorizontal(EditText editor, boolean right) {
        Editable text = editor.getText();
        int len = text != null ? text.length() : 0;
        int pos = editor.getSelectionEnd();
        if (pos < 0) pos = len;
        int next = right ? Math.min(len, pos + 1) : Math.max(0, pos - 1);
        editor.setSelection(next);
        return true;
    }

    static boolean moveVertical(EditText editor, boolean down) {
        Editable editable = editor.getText();
        String s = editable != null ? editable.toString() : "";
        int len = s.length();
        int pos = editor.getSelectionEnd();
        if (pos < 0 || pos > len) pos = len;

        int lineStart = pos;
        while (lineStart > 0 && s.charAt(lineStart - 1) != '\n') lineStart--;
        int col = pos - lineStart;

        int target;
        if (!down) {
            if (lineStart == 0) {
                target = 0;
            } else {
                int prevEnd = lineStart - 1;
                int prevStart = prevEnd;
                while (prevStart > 0 && s.charAt(prevStart - 1) != '\n') prevStart--;
                target = Math.min(prevEnd, prevStart + col);
            }
        } else {
            int lineEnd = pos;
            while (lineEnd < len && s.charAt(lineEnd) != '\n') lineEnd++;
            if (lineEnd >= len) {
                target = len;
            } else {
                int nextStart = lineEnd + 1;
                int nextEnd = nextStart;
                while (nextEnd < len && s.charAt(nextEnd) != '\n') nextEnd++;
                target = Math.min(nextEnd, nextStart + col);
            }
        }
        editor.setSelection(target);
        return true;
    }

    static void insertNewline(EditText editor) {
        Editable editable = editor.getText();
        String s = editable != null ? editable.toString() : "";
        int pos = editor.getSelectionEnd();
        if (pos < 0 || pos > s.length()) pos = s.length();
        String updated = s.substring(0, pos) + "\n" + s.substring(pos);
        editor.setText(updated);
        editor.setSelection(pos + 1);
    }

    /**
     * Guards against Mojang's nativeSetTextboxText bug where a trailing '\n'
     * is treated as "append newline" on deletion or mid-line edits.
     * Returns null when the edit was handled as trailing backspace(s).
     */
    static String sanitizeTrailingNewline(String text, int start, int before, int count, Runnable sendBackspace) {
        if (text == null) return "";
        if (!text.endsWith("\n")) return text;

        if (before > count && start == text.length()) {
            int deleted = before - count;
            for (int i = 0; i < deleted; i++) sendBackspace.run();
            return null;
        }
        if (count > before && start + count == text.length()) {
            return text;
        }
        int end = text.length();
        while (end > 0 && text.charAt(end - 1) == '\n') end--;
        return text.substring(0, end);
    }
}
