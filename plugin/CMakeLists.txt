cmake_minimum_required(VERSION 3.22)
project(AIStemSeparator VERSION 1.0.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if(TARGET juce::juce_core)
  # JUCE ya viene cargado por otro proyecto
elseif(DEFINED JUCE_DIR_LOCAL)
  add_subdirectory(${JUCE_DIR_LOCAL} juce EXCLUDE_FROM_ALL)
else()
  include(FetchContent)
  FetchContent_Declare(juce GIT_REPOSITORY https://github.com/juce-framework/JUCE GIT_TAG 7.0.12 GIT_SHALLOW ON)
  FetchContent_MakeAvailable(juce)
endif()

juce_add_plugin(AIStemSeparator
  COMPANY_NAME "AIStemSeparator"
  BUNDLE_ID com.aistemseparator.plugin
  PLUGIN_MANUFACTURER_CODE Aist
  PLUGIN_CODE Stm1
  FORMATS VST3 Standalone
  PRODUCT_NAME "AI Stem Separator"
  VST3_CATEGORIES Fx Tools
  NEEDS_CURL TRUE
  VST3_AUTO_MANIFEST FALSE)

target_sources(AIStemSeparator PRIVATE Source/Procesador.cpp Source/Motor.cpp Source/Ventana.cpp)
target_compile_definitions(AIStemSeparator PUBLIC
  JUCE_WEB_BROWSER=0
  JUCE_USE_CURL=$<IF:$<PLATFORM_ID:Linux>,1,0>
  JUCE_VST3_CAN_REPLACE_VST2=0
  JUCE_DISPLAY_SPLASH_SCREEN=1)
target_link_libraries(AIStemSeparator
  PRIVATE juce::juce_audio_utils
  PUBLIC juce::juce_recommended_config_flags)
