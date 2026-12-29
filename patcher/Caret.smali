.class public final Lcom/mojang/minecraftpe/Caret;
.super Ljava/lang/Object;

# Hybrid caret offset for MCPE 1.1.4.51:
# UTF-8 byte count for previous '\n'-delimited lines [0, lineStart)
# plus Unicode codepoint count inside the current line [lineStart, charEnd).
.method public static caretOffset(Ljava/lang/CharSequence;I)I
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
