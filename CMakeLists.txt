cmake_minimum_required(VERSION 3.15)

project(HapticDroneBridge LANGUAGES CXX)

set(MAVSDK_DIR
    "${CMAKE_CURRENT_SOURCE_DIR}/external/MAVSDK-install/lib/cmake/MAVSDK"
    CACHE PATH "Directory containing MAVSDKConfig.cmake"
)

set(CHAI3D_DIR
    "${CMAKE_CURRENT_SOURCE_DIR}/external/chai3d-build"
    CACHE PATH "Directory containing chai3dConfig.cmake"
)

find_package(MAVSDK CONFIG REQUIRED)
find_package(CHAI3D CONFIG REQUIRED)

add_executable(HapticDroneBridge
    src/HapticDroneBridge.cpp
)

target_include_directories(HapticDroneBridge
    PRIVATE ${CHAI3D_INCLUDE_DIRS}
)

target_compile_features(HapticDroneBridge
    PRIVATE cxx_std_17
)

target_link_libraries(HapticDroneBridge
    PRIVATE MAVSDK::mavsdk ${CHAI3D_LIBRARIES}
)
