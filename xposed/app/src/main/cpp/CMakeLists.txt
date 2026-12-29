cmake_minimum_required(VERSION 3.22.1)
project(mcpe_desktop C)

add_library(mcpe_desktop SHARED
    mcpe_desktop_hook.c
)

target_compile_options(mcpe_desktop PRIVATE
    -O2
    -Wall
    -Wextra
    -Werror
    -fvisibility=hidden
)

target_link_libraries(mcpe_desktop
    android
    log
    dl
)
