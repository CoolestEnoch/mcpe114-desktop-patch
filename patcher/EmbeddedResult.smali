.class public final Llocal/mcpe/EmbeddedResult;
.super Ljava/lang/Object;
.implements Lkotlin/jvm/functions/Function1;
.field private final host:Landroid/app/Activity;

.method public constructor <init>(Landroid/app/Activity;)V
    .locals 0
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Llocal/mcpe/EmbeddedResult;->host:Landroid/app/Activity;
    return-void
.end method

.method public invoke(Ljava/lang/Object;)Ljava/lang/Object;
    .locals 1
    iget-object v0, p0, Llocal/mcpe/EmbeddedResult;->host:Landroid/app/Activity;
    invoke-static {v0,p1}, Llocal/mcpe/Embedded;->result(Landroid/app/Activity;Ljava/lang/Object;)V
    sget-object v0, Lkotlin/Unit;->INSTANCE:Lkotlin/Unit;
    return-object v0
.end method
