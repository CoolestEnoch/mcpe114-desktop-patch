.class final Lcom/mojang/minecraftpe/Haptics;
.super Ljava/lang/Object;

# The translated activity is hosted on a virtual display. Its parent is the
# real Android activity, whose context carries the installed package identity.
.method public static pulse(Landroid/app/Activity;I)V
    .locals 6
    if-lez p1, :done
    :try_start
    invoke-virtual {p0}, Landroid/app/Activity;->getParent()Landroid/app/Activity;
    move-result-object v0
    if-eqz v0, :check_embedded
    move-object v1, v0
    goto :have_ctx
    :check_embedded
    move-object v1, p0
    :try_emb_start
    invoke-static {}, Llocal/mcpe/Embedded;->hostContext()Landroid/content/Context;
    move-result-object v0
    if-eqz v0, :have_ctx
    move-object v1, v0
    :try_emb_end
    .catch Ljava/lang/Throwable; {:try_emb_start .. :try_emb_end} :have_ctx
    :have_ctx
    sget v2, Landroid/os/Build$VERSION;->SDK_INT:I
    const/16 v3, 0x1f
    if-lt v2, v3, :legacy_service
    invoke-static {v1}, Lcom/mojang/minecraftpe/Haptics;->defaultMotor(Landroid/content/Context;)Landroid/os/Vibrator;
    move-result-object v0
    if-nez v0, :motor
    :legacy_service
    const-string v3, "vibrator"
    invoke-virtual {v1, v3}, Landroid/content/Context;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/os/Vibrator;
    :motor
    if-eqz v0, :done
    invoke-virtual {v0}, Landroid/os/Vibrator;->hasVibrator()Z
    move-result v3
    if-eqz v3, :done
    # MC normally asks for 24 ms. Make short pulses easier to feel.
    const/16 v3, 0x23
    invoke-static {v3, p1}, Ljava/lang/Math;->max(II)I
    move-result v3
    int-to-long v3, v3
    const/16 v5, 0x21
    if-lt v2, v5, :check_oreo
    invoke-static {v0, v3, v4}, Lcom/mojang/minecraftpe/Haptics;->mediaModern(Landroid/os/Vibrator;J)V
    goto :sent
    :check_oreo
    const/16 v5, 0x1a
    if-lt v2, v5, :legacy_pulse
    invoke-static {v0, v3, v4}, Lcom/mojang/minecraftpe/Haptics;->mediaLegacy(Landroid/os/Vibrator;J)V
    goto :sent
    :legacy_pulse
    invoke-virtual {v0, v3, v4}, Landroid/os/Vibrator;->vibrate(J)V
    :sent
    const-string v0, "MCHaptics"
    const-string v1, "Requested block feedback"
    invoke-static {v0, v1}, Landroid/util/Log;->d(Ljava/lang/String;Ljava/lang/String;)I
    :try_end
    .catch Ljava/lang/Throwable; {:try_start .. :try_end} :fail
    :done
    return-void
    :fail
    move-exception v0
    const-string v1, "MCHaptics"
    const-string v2, "Vibration request failed"
    invoke-static {v1, v2, v0}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    return-void
.end method

.method private static defaultMotor(Landroid/content/Context;)Landroid/os/Vibrator;
    .locals 1
    const-string v0, "vibrator_manager"
    invoke-virtual {p0, v0}, Landroid/content/Context;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/os/VibratorManager;
    if-nez v0, :available
    const/4 v0, 0x0
    return-object v0
    :available
    invoke-virtual {v0}, Landroid/os/VibratorManager;->getDefaultVibrator()Landroid/os/Vibrator;
    move-result-object v0
    return-object v0
.end method

.method private static mediaModern(Landroid/os/Vibrator;J)V
    .locals 2
    const/16 v0, 0xff
    invoke-static {p1, p2, v0}, Landroid/os/VibrationEffect;->createOneShot(JI)Landroid/os/VibrationEffect;
    move-result-object v0
    # VibrationAttributes.USAGE_MEDIA = 19 (0x13)
    const/16 v1, 0x13
    invoke-static {v1}, Landroid/os/VibrationAttributes;->createForUsage(I)Landroid/os/VibrationAttributes;
    move-result-object v1
    invoke-virtual {p0, v0, v1}, Landroid/os/Vibrator;->vibrate(Landroid/os/VibrationEffect;Landroid/os/VibrationAttributes;)V
    return-void
.end method

.method private static mediaLegacy(Landroid/os/Vibrator;J)V
    .locals 3
    const/16 v0, 0xff
    invoke-static {p1, p2, v0}, Landroid/os/VibrationEffect;->createOneShot(JI)Landroid/os/VibrationEffect;
    move-result-object v0
    new-instance v1, Landroid/media/AudioAttributes$Builder;
    invoke-direct {v1}, Landroid/media/AudioAttributes$Builder;-><init>()V
    # AudioAttributes.USAGE_GAME = 14 (0xe), CONTENT_TYPE_SONIFICATION = 4
    const/16 v2, 0xe
    invoke-virtual {v1, v2}, Landroid/media/AudioAttributes$Builder;->setUsage(I)Landroid/media/AudioAttributes$Builder;
    const/4 v2, 0x4
    invoke-virtual {v1, v2}, Landroid/media/AudioAttributes$Builder;->setContentType(I)Landroid/media/AudioAttributes$Builder;
    invoke-virtual {v1}, Landroid/media/AudioAttributes$Builder;->build()Landroid/media/AudioAttributes;
    move-result-object v1
    invoke-virtual {p0, v0, v1}, Landroid/os/Vibrator;->vibrate(Landroid/os/VibrationEffect;Landroid/media/AudioAttributes;)V
    return-void
.end method
