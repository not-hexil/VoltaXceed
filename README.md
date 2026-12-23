# VoltaXceed for the RTX 5070 Ti

A fork of [VoltaXceed](https://github.com/wjsghk7664/VoltaXceed) for one setup: **Qwen4-35B-A3B on a single RTX 5070 Ti 16 GB**, with the rest of the model in system RAM.

> **Development is halted until further notice (since 2026-12-23).** [Basalt](https://github.com/jesdga95/basalt) already has the Blackwell kernels this fork was going to write, and its users report higher speeds on the same card. We are testing it and other engines first, and will update this page when we know more. The code stays available as it is, and this version has not been built or tested on the RTX 5070 Ti.

The original engine targets Tesla V100 cards, several model families and multi-GPU servers. This fork removes what that one setup does not need. The planned tuning for Blackwell was not started.

## Use another project if you have different hardware or models

| You have | Go to |
| --- | --- |
| An RTX 50 series card and want an engine that is actively developed | [Basalt](https://github.com/jesdga95/basalt) |
| Tesla V100 or Titan V, or several of them | [VoltaXceed](https://github.com/wjsghk7664/VoltaXceed) |
| Any other NVIDIA card from Pascal to Blackwell, or another model | [CUDAXceed](https://github.com/wjsghk7664/CUDAXceed), the original all-architecture engine |

## Status

- **Kernels:** the generic `portable` pack. There are no kernels tuned for Blackwell yet.
- **Measured on v0.3.7, before this fork:** 222 tok/s mean decode with the tuned settings at 64K context, against 71 tok/s for llama.cpp at 128K on the same machine. See [the benchmark](docs/BENCHMARK_RTX5070TI.md). This branch is based on a newer upstream version and has not been measured yet.
- **Default mode is lossy.** The benchmark explains how to turn expert skipping off and what that costs.

## Build

Linux, CUDA 13, CMake 3.26 or newer:

```bash
cmake -B build -DVX_ALLOW_UNSUPPORTED_COMPILER=ON
cmake --build build -j
```

The defaults select the `portable` pack and `120a-real`. `VX_ALLOW_UNSUPPORTED_COMPILER` is only needed when your GCC is newer than your CUDA version supports.

The command to start the server, with the memory settings this card needs, is in [the benchmark](docs/BENCHMARK_RTX5070TI.md#tuned-command).

## Taking changes from upstream

`scripts/sync_upstream.py` merges new VoltaXceed commits and drops everything listed in `fork/prune.txt`:

```bash
scripts/sync_upstream.py          # dry run: report only
scripts/sync_upstream.py apply    # asks, then commits on a sync/ branch
scripts/sync_upstream.py test     # builds and tests it in a sandbox without network
scripts/sync_upstream.py push     # asks, then updates the fork branch and pushes it to origin
```

New files in folders this fork does not have stop `apply` until you add them to `fork/prune.txt` or accept them. `push` refuses anything that has not passed `test`. The tests do not measure speed or answer quality.

## Documentation

- [Benchmark on the RTX 5070 Ti](docs/BENCHMARK_RTX5070TI.md)
- [Command line and environment variables](docs/CLI_AND_ENV.md)
- [Precision modes](docs/PRECISION_MODES.md)
- [Quality guide](docs/QUALITY_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)

Except for the benchmark, these come from upstream and still describe Volta and multi-GPU features.

## Credits and license

MIT, like the original. See [CREDITS.md](CREDITS.md), [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
