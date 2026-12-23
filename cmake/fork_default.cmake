# Defaults of this fork: one RTX 5070 Ti (Blackwell sm_120), generic kernel pack until a Blackwell pack exists.
set(CX_ARCH_PACK "portable" CACHE STRING "Architecture optimization pack under src/arch/<pack>")
if(NOT DEFINED CX_CUDA_ARCH AND NOT DEFINED VX_CUDA_ARCH AND NOT DEFINED VX_CUDA_ARCHS AND NOT CX_NATIVE_ARCH AND NOT VX_NATIVE_ARCH AND (NOT DEFINED CMAKE_CUDA_ARCHITECTURES OR CMAKE_CUDA_ARCHITECTURES STREQUAL "" OR CMAKE_CUDA_ARCHITECTURES STREQUAL "52"))
  set(CX_CUDA_ARCH "120a-real")
endif()
