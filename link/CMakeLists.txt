cmake_minimum_required(VERSION 3.21)

# SkyforgeLink.dll: the live link's SKSE plugin (docs/live-link.md). GPL-3.0-or-later, as CommonLibSSE-NG is (LICENSE).
# Built by build.ps1; the DLL is copied to app/data/link, where Skyforge ships it from.
project(SkyforgeLink VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
# (static C runtime: nothing for the player to install; the published CommonLib bundles are /MD, so it's built here)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

find_package(nlohmann_json CONFIG REQUIRED)

# CommonLibSSE-NG (alandtse's, v20.0.0): SE + AE in one DLL; 1.7.99+ needs Address Library format 5, which SKSE 2.3
# insists on and v16.3+ declares. VR, tests and patch-safety (it would fetch MinHook while configuring) off.
set(COMMONLIB_DIR "E:/SkyforgeLink/CommonLibSSE-NG" CACHE PATH "CommonLibSSE-NG source")
set(BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(ENABLE_SKYRIM_VR OFF CACHE BOOL "" FORCE)
set(SKSE_SUPPORT_PATCH_SAFETY OFF CACHE BOOL "" FORCE)
add_subdirectory("${COMMONLIB_DIR}" commonlib EXCLUDE_FROM_ALL)
# (a source build doesn't bring in add_commonlibsse_plugin(); only its prebuilt branch does)
include("${COMMONLIB_DIR}/cmake/CommonLibSSE.cmake")

add_commonlibsse_plugin(${PROJECT_NAME}
    NAME "SkyforgeLink"
    AUTHOR "Skyforge"
    USE_ADDRESS_LIBRARY
    SOURCES src/main.cpp)

target_link_libraries(${PROJECT_NAME} PRIVATE nlohmann_json::nlohmann_json winhttp)
target_compile_options(${PROJECT_NAME} PRIVATE /EHa /utf-8 /Zc:preprocessor)
target_precompile_headers(${PROJECT_NAME} PRIVATE src/PCH.h)
