.class final Lcom/mojang/minecraftpe/Capture;
.super Ljava/lang/Object;
.implements Ljava/lang/Runnable;
.field private owner:Landroid/app/Activity;
.field private enable:Z

.method constructor <init>(Landroid/app/Activity;Z)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1,p0,Lcom/mojang/minecraftpe/Capture;->owner:Landroid/app/Activity;
    iput-boolean p2,p0,Lcom/mojang/minecraftpe/Capture;->enable:Z
    return-void
.end method

.method public run()V
    .locals 3
    iget-object v0,p0,Lcom/mojang/minecraftpe/Capture;->owner:Landroid/app/Activity;
    iget-boolean v1,p0,Lcom/mojang/minecraftpe/Capture;->enable:Z
    if-eqz v1,:check_host
    # Some chat exit paths resume gameplay without a matching IME callback.
    move-object v2,v0
    check-cast v2,Lcom/mojang/minecraftpe/MainActivity;
    invoke-virtual {v2}, Lcom/mojang/minecraftpe/MainActivity;->hideKeyboard()V
    :check_host
    invoke-virtual {v0}, Landroid/app/Activity;->getParent()Landroid/app/Activity;
    move-result-object v2
    if-eqz v2,:direct_view
    :try_host_start
    check-cast v2,Ldev/armbat/MainActivity;
    invoke-virtual {v2,v1}, Ldev/armbat/MainActivity;->mcCapture(Z)Z
    move-result v2
    if-eqz v2,:direct_view
    return-void
    :try_host_end
    .catch Ljava/lang/Throwable; {:try_host_start .. :try_host_end} :direct_view
    :direct_view
    invoke-virtual {v0}, Landroid/app/Activity;->getWindow()Landroid/view/Window;
    move-result-object v0
    invoke-virtual {v0}, Landroid/view/Window;->getDecorView()Landroid/view/View;
    move-result-object v0
    if-eqz v1,:release
    const/4 v2,0x1
    invoke-virtual {v0,v2}, Landroid/view/View;->setFocusableInTouchMode(Z)V
    invoke-virtual {v0}, Landroid/view/View;->requestFocus()Z
    invoke-virtual {v0}, Landroid/view/View;->requestPointerCapture()V
    return-void
    :release
    invoke-virtual {v0}, Landroid/view/View;->releasePointerCapture()V
    return-void
.end method
