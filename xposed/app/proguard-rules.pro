-dontwarn io.github.libxposed.annotation.**
-adaptresourcefilecontents META-INF/xposed/java_init.list
-keep class com.mc114.fix.LegacyXposedEntry {
    public <init>();
}
-keep class com.mc114.fix.ModernXposedEntry {
    public <init>();
}
-keep class com.mc114.fix.NativeBridge { *; }
