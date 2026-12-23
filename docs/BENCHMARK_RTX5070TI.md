# VoltaXceed on an RTX 5070 Ti: benchmark

Local measurements of VoltaXceed v0.3.7 (commit 368e8b3) with Qwen4-35B-A3B on one 16 GB Blackwell card, compared with llama.cpp on the same machine and model file. Measured 2026-12-22 and 2026-12-23. These are not the project's official numbers; those are in `BENCHMARKS.md` of the VoltaXceed repo.

The same text is kept in two places: `~/Projects/VoltaXceed/docs/BENCHMARK_RTX5070TI.md` and `~/Projects/llm-workspace/docs/voltaxceed-benchmark.md`. Edit the first and copy it over the second. The full lab notes are in section 8 of `~/Projects/llm-workspace/docs/benchmark.md`.

## Summary

- **Speed:** the tuned setup decodes at 222 tok/s on average, 3.1x the live llama.cpp setup (71 tok/s). The tuned setup has 64K context and the live one 128K; at 128K with the same settings it is 2.8x.
- **Quality:** no difference found in a 34-task gate (30/34 against 29/34). The gate ran with expert skipping on. With skipping off there is only a 20-task screen so far.
- **Lossy by default:** default mode skips low-weight experts and uses other approximations. Turning the skipping off costs about 13% and makes repeated greedy runs identical on 9/9 prompts.
- **Main weaknesses on this machine:** VRAM is tight, an out-of-memory error leaves the server failing every request, and an 11.5 GB table must stay in the page cache.
- **Status:** test setup only. It does not serve any live model.

## Test machine and software

| | |
| --- | --- |
| GPU | RTX 5070 Ti 16 GB, 70 SMs, PCIe 5.0 x16 (57.9 GB/s host to device) |
| CPU, RAM | Ryzen 7 9700X (8 cores), 48 GB DDR5 (about 56 GB/s read) |
| VoltaXceed build | `portable` kernel pack, `-DCX_CUDA_ARCH=120a-real`, CUDA 13.5, GCC 16.2.1, compiled in 704 s |
| Model | Qwen4-35B-A3B `UD-Q4_K_XL` GGUF (two files, 24.7 + 11.5 GB) with its embedded MTP drafter |
| llama.cpp baseline | same GGUF, 25 CPU expert layers, `q8_0` KV cache, no speculation |

There are no hand-tuned Blackwell kernels. The tuned kernels in this repo are for Volta (sm_70) only. `vx gpu-kcheck` reported 0 failures with the portable pack.

## Decode speed

Nine greedy prompts, 256 tokens each, thinking off, one request at a time. Values are tok/s for the first pass of each prompt, so nothing is replayed from an earlier identical request. The mean is harmonic.

| Setup | code | code | json | json | prose | prose | code 16K | edit | edit | Mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| llama.cpp, live settings, 128K | 71 | 71 | 71 | 71 | 71 | 71 | 70 | 71 | 70 | 71 |
| llama.cpp, MTP n-max 4 + ngram-mod, 128K | 104 | 117 | 116 | 122 | 68 | 51 | 98 | 176 | 181 | 99 |
| vx default + MTP, 128K, automatic memory | 225 | 260 | 244 | 266 | 175 | 157 | 204 | 248 | 256 | 219 |
| vx default + MTP, 128K, safe memory margin ("original") | 232 | 262 | 242 | 275 | 177 | 186 | 208 | 262 | 262 | 229 |
| vx default + DFlash2, 128K | 147 | 226 | 219 | 265 | 170 | 159 | 202 | 248 | 232 | 200 |
| vx skipping off + MTP, 128K | 198 | 233 | 209 | 233 | 164 | 170 | 162 | 214 | 214 | 196 |
| **vx skipping off + MTP, 64K ("tuned")** | 218 | 261 | 239 | 272 | 179 | 182 | 191 | 253 | 253 | **222** |
| vx reproducible, no speculation, 128K | 50 | 50 | 50 | 50 | 50 | 50 | 34 | 40 | 40 | 45 |
| vx reproducible, MTP `--draft 7`, 128K | 50 | 63 | 59 | 68 | 28 | 22 | 42 | 65 | 60 | 44 |

- **Run-to-run spread:** about 1.5% between two identical runs (197 and 200 tok/s for skipping off at 128K).
- **Content matters:** speculation accepts more on code and edits than on prose, so prose is the slowest type.
- **DFlash2** (RadixArk drafter) is not faster than the embedded MTP, and it needs a larger memory margin (`reserve_extra_mb=2300`).
- **Without speculation**, default mode reaches 58-125 tok/s (best of two passes): faster than llama.cpp on code and JSON, slower on edits.
- **Long prompts:** a 54.5K-token prompt plus a 600-token sampled answer took 30 s in total with the tuned setup.

## Expert skipping

Default mode drops experts that the router ranks low when they are not in VRAM. `tail_skip=-1;tail_depth=-1` in `VX_S3` turns this off.

| 128K context | Skipping on | Skipping off |
| --- | --- | --- |
| Mean decode | 229 tok/s | 197-200 tok/s |
| Cost by content | | prose 7-9%, code and JSON 11-15%, edits 18%, code at 16K 22% |
| Same text on a repeat run | 4/9 prompts | 9/9 prompts |
| Same text as reproducible mode | not compared | 7/9 prompts |

With skipping off, these approximations are still active: FP16 KV cache, the `hc3_expert` kernel, q8 CPU activations, and two prefill paths (`pf-gdn-gch`, `pf-hi-dense64`).

## Modes

| Mode | Result on this card |
| --- | --- |
| `default` | Fast and lossy. Not deterministic with skipping on. |
| `reproducible` | Deterministic. MTP output equals no-speculation output on 9/9 prompts. Slower than llama.cpp, because all missing experts are pulled over PCIe. |
| `exact` | Does not start: it accepts only verified architectures, currently sm_70. |
| `lossless` | Not tested. |

## Quality

**Gate, 34 results.** Thinking on, temperature 1.0, Pi agent harness, tests or exact answers decide. VoltaXceed ran in default mode with MTP and skipping on.

| | llama.cpp, no MTP | llama.cpp, MTP + ngram-mod | VoltaXceed |
| --- | --- | --- | --- |
| Planner, exact answers | 15/16 | 16/16 | 16/16 |
| Coder, tests | 14/18 | 13/18 | 14/18 |
| **Total** | **29/34** | **29/34** | **30/34** |
| Planner time, tokens | 1031 s, 74K | 1107 s, 85K | 312 s, 62K |
| Coder time, tokens | 5944 s, 419K | 6894 s, 477K | 5466 s, 637K |

Each coder task ran once, so a gap of one or two tasks is noise. The no-MTP column reuses earlier runs at 64K context. On coder tasks VoltaXceed wrote 1.5x the tokens and also waited on slow tests that the model wrote, so the total time was only 1.1x better. The lookup table was not checked for this run, so its times may be too high.

**Screen, 20 short tasks.** Greedy, thinking off.

| | Extraction mean F1 | Planner exact |
| --- | --- | --- |
| llama.cpp | 0.981 | 5/8 |
| VoltaXceed, skipping on, three passes | 0.961-0.975 | 5/8, 6/8, 5/8 |
| VoltaXceed, skipping off, one pass | 0.964 | 5/8 |

**`coder-mini`, 12 coding tasks.** In progress: llama.cpp, original and tuned VoltaXceed, once at 128K and once at 64K. In this test "original" and "tuned" share the same context and differ only in expert skipping. Results will be added here.

## Tuning for this card

One change at a time on top of skipping off at 128K (mean 197-200 tok/s, 105 expert misses per decode window).

| Change | Mean tok/s | Misses per window | Verdict |
| --- | --- | --- | --- |
| `--ctx 65536` | 222 | 62 | keep |
| `--prefill-ws-mb 1600` | 190 | 122 | slower |
| `ws_lend=1` | 199 | 105 | never lent any memory |
| `cpus=1-6`, `VX_CPU_ISA=avx512vnni` | 197 | 104 | did not take effect: the log still shows 2 workers and AVX2 |
| `--draft 4` | 195 | 79 | better on prose, worse on edits |
| 64K with smaller VRAM margins | 222-223 | 56 | no gain, less free VRAM |

About 7 of the 18 ms per decode window go to pulling missing experts over PCIe, so experts in VRAM are what limits speed. The CPU did no expert work in any run.

## Memory

| | |
| --- | --- |
| Experts in host RAM | about 21 GB, pinned |
| Per-layer embedding (PLE) table | 11.5 GB, in the page cache, not pinned |
| Free RAM left on this 48 GB machine | about 11 GB with a desktop running |
| Lowest free VRAM in the stress test | 228 MiB (tuned setup) |

The stress test used two prompts of 53-55K tokens, one of 19K, temperature 1.0 and a dropped connection. It passed at 64K. It is one short run, not a long soak.

## Problems found, and what works

1. **Out of memory with sampling on.** The automatic memory settings failed on the first request at temperature 1.0, and every later request failed too. Use `VX_S3="reserve_extra_mb=1200;grow=512"` and restart the server if it happens. The separator is `;`, not a comma.
2. **PLE table evicted from the page cache.** Decode fell to 50-113 tok/s and a 13.7K-token prompt took 78 s. After loading, release the first GGUF file from the page cache and read the second one. Locking it in RAM needs a higher locked-memory limit than the 8 MB set here.
3. **PCIe link asleep at start.** An idle card sits at Gen1 or Gen2, and the probe caches that slow value, which leads to a bad placement plan. Repeat `vx probe --remeasure` until it reads above 45 GB/s.
4. **DFlash2 out of memory.** With the automatic margin the drafter failed and every answer was empty. Use `reserve_extra_mb=2300`.

## Tuned command

```bash
VX_S3="reserve_extra_mb=1200;grow=512;tail_skip=-1;tail_depth=-1" \
./build-sm120/vx serve <model>-00001-of-00002.gguf \
  --host 127.0.0.1 --port 8092 --slots 1 --ctx 65536 --lang-guard off \
  --mode default --no-relax --drafter @embedded \
  --temperature 1.0 --top-p 0.95 --top-k 20 --min-p 0
```

All runs were made in a sandbox without network access. The scripts are in `~/Projects/llm-workspace/bench/vx/`, and the raw results in `~/Projects/VoltaXceed/build-sm120/run/`.

## Not tested yet

- A full quality gate with skipping off, and 64K context with skipping on.
- `lossless` mode, more than one request at a time, and image input.
- Long uptime, and recovery after an out-of-memory error.
- Tuned Blackwell kernels.
