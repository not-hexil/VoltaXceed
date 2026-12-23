# Credits

This project is a fork of **[VoltaXceed](https://github.com/wjsghk7664/VoltaXceed)** by [wjsghk7664](https://github.com/wjsghk7664), taken from commit `1ec65a7` (2026-12-22). The engine is their work: expert offloading, speculative decoding, the kernels, the planner and the server.

VoltaXceed itself builds on **[CUDAXceed](https://github.com/wjsghk7664/CUDAXceed)** by the same author, the original engine for all NVIDIA architectures from Pascal to Blackwell.

This fork only narrows the engine to Qwen4-35B-A3B on one RTX 5070 Ti and tunes it for that card. The full upstream history is kept in git.

VoltaXceed also includes or adapts code from other projects, among them ggml and llama.cpp, Strata, FreeToken, BASALT, cpp-httplib and Random123. Their notices and licenses are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The original copyright notice stays in [LICENSE](LICENSE).
