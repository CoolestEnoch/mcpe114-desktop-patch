.class public final Lio/mrarm/mctoolbox/launcher/Bootstrap;
.super Ljava/lang/Object;
.implements Lio/mrarm/mctoolbox/tml/TMLNativeInterface$LogMessageCallback;

.method public static start(Landroid/app/Activity;)V
    .locals 8
    invoke-virtual {p0}, Landroid/app/Activity;->getApplicationInfo()Landroid/content/pm/ApplicationInfo;
    move-result-object v0
    iget-object v1, v0, Landroid/content/pm/ApplicationInfo;->nativeLibraryDir:Ljava/lang/String;
    const-string v0, "/libmodloader.so"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    invoke-static {v0}, Lio/mrarm/mctoolbox/tml/TMLImplementation;->init(Ljava/lang/String;)Lio/mrarm/mctoolbox/tml/TMLNativeInterface;
    move-result-object v0
    new-instance v6, Lio/mrarm/mctoolbox/launcher/Bootstrap;
    invoke-direct {v6}, Lio/mrarm/mctoolbox/launcher/Bootstrap;-><init>()V
    invoke-interface {v0,v6}, Lio/mrarm/mctoolbox/tml/TMLNativeInterface;->setLogMessageCallback(Lio/mrarm/mctoolbox/tml/TMLNativeInterface$LogMessageCallback;)V
    invoke-static {v0}, Lio/mrarm/mctoolbox/tml/TML;->setNativeInterface(Lio/mrarm/mctoolbox/tml/TMLNativeInterface;)V
    const-string v0, "/libminecraftpe.so"
    invoke-virtual {v1, v0}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v2
    invoke-virtual {p0}, Landroid/app/Activity;->getAssets()Landroid/content/res/AssetManager;
    move-result-object v3
    invoke-virtual {p0}, Landroid/app/Activity;->getFilesDir()Ljava/io/File;
    move-result-object v4
    invoke-virtual {v4}, Ljava/io/File;->getAbsolutePath()Ljava/lang/String;
    move-result-object v4
    const-string v6, "/tml"
    invoke-virtual {v4, v6}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v4
    new-instance v5, Lio/mrarm/mctoolbox/tml/TMLModList;
    invoke-direct {v5}, Lio/mrarm/mctoolbox/tml/TMLModList;-><init>()V
    # MOD_LIST
    new-instance v0, Lio/mrarm/mctoolbox/launcher/LauncherInterfaceImpl;
    invoke-direct/range {v0 .. v5}, Lio/mrarm/mctoolbox/launcher/LauncherInterfaceImpl;-><init>(Ljava/lang/String;Ljava/lang/String;Landroid/content/res/AssetManager;Ljava/lang/String;Lio/mrarm/mctoolbox/tml/TMLModList;)V
    invoke-static {v0}, Lio/mrarm/mctoolbox/metal/LauncherImplementation;->setInterface(Lio/mrarm/mctoolbox/metal/LauncherInterface;)V
    return-void
.end method

.method public constructor <init>()V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    return-void
.end method

.method public onLogMessage(ILjava/lang/String;Ljava/lang/String;)V
    .locals 0
    invoke-static {p1,p2,p3}, Landroid/util/Log;->println(ILjava/lang/String;Ljava/lang/String;)I
    return-void
.end method
