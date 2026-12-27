# From host simulation to a watch OS

## Decision today

Keep the execution target on the host. The next high-value evidence is a revision-specific board identification from Noise or an existing licensed teardown with a legible chip marking, plus the matching component manufacturer's technical documentation. No physical access is needed for the current phase. Do not open, probe, reset, pair, unlock, erase, flash or otherwise change the watch for this investigation.

### What we know

| Evidence | What it supports | What remains open |
| --- | --- | --- |
| [Project verification summary](../verification_summary.json) at `7761b59` | Reported product, Apricot protocol and firmware 1.3.3 | No original live report, binary, hardware revision or processor identification |
| [SDK constants](../openpulse/constants.py) and [device decoder](../openpulse/decoders/device.py) | Read-only command contract and decoded identity fields | Neither a BLE UUID nor the reported equipment ID 30006 encodes a documented CPU identity |
| [Noise product page](https://www.gonoise.com/products/noise-colorfit-pulse-2-max-smartwatch), DISPLAY and FAQ, reviewed 2026-12-13 | Product-level 1.85-inch touch TFT LCD, 240 × 284 pixels, Bluetooth 5.3 marketing specification | Panel controller, pixel order, bus, storage and board variants |
| Repository inventory at `7761b59` | Python SDK, tests, verification summary | No firmware image, package manifest, board schematic, linker map, target compiler configuration or recovery manual |

“Single chip BT calling” is a product description. It cannot distinguish a processor family or identify which core runs the UI. A phone app, a fitness protocol, a watch face file and a system firmware package are separate artifacts. A synthetic test that decodes correctly establishes host software behavior only.

### Evidence discipline

Use [the intake form](INTAKE.md) for each source. Register public citations in [evidence.json](evidence.json). Keep unverified alternatives and contradictory evidence in review notes. Scope each conclusion to its exact revision. For a verified answer include a value, revision, reviewer and at least two independent technical source IDs. A human reviewer must assess independence and resolve conflicts. The script checks structure and consistency only. Even a fully populated ledger cannot authorize hardware operations.

## Research sequence

1. **Identify the board and processor.** Match external model and regulatory identifiers from existing sanitized documentation to a dated vendor board listing or published internal photos. Record PCB revision and literal package markings without serial numbers. Distinguish the application processor from radio, sensor and external memory devices. Cross-reference the exact ordering code with vendor documentation for ISA, extensions, endianness, cores, floating point ABI, clocks and memory. If markings are ambiguous, retain several hypotheses without picking a compiler.
2. **Classify the OTA artifact.** Seek a lawfully supplied, stock package and official manifest matching model, region, revision and build. Record hashes and release provenance locally. Establish full versus delta, prerequisite version, intended component, package version, lengths and integrity metadata from published documentation. Treat authentication and target compatibility as unknown until checked through vendor-supported verification. Stop on unavailable, opaque or undocumented formats. An archive prefix or matching version string alone proves neither.
3. **Document startup and memory.** Use revision-specific vendor references to diagram reset owner, boot stages, required trust chain, supported application entry and recovery environment. Record RAM, internal/external storage, reserved calibration, radio, user and update regions separately. Require start, size, units, permissions, erase granularity and source citation for each range. Check overlaps, alignment, overflow and reserved-space exclusion offline. Do not generate a linker script from assumed addresses.
4. **Assess backup and recovery independently.** A read-only fitness sync is not a firmware backup. A delta update cannot restore a missing base. A stock application image might omit calibration or device-specific data. Require documentation of a supported complete backup, its integrity checks, scope, privacy protections and a vendor recovery route that works with a nonbooting application. Establish whether rollback and restoration are permitted for the revision. A factory reset is not evidence of firmware recovery. Both backup and recovery are currently unproven. If either is unavailable, keep physical deployment out of scope.
5. **Select the target tools.** Record the exact vendor BSP release, redistribution terms, compiler target and version, ABI, C library, assembler, startup objects, linker and emulator support. Confirm a vendor sample builds reproducibly without device access. Inspect its map against the reviewed memory table. Only select an emulator with the correct core and documented peripheral coverage. A generic CPU emulator cannot validate the watch board.
6. **Compare execution models.** Start with the single-owner event loop below. Evaluate eligible RTOS ports on a host or supported virtual platform before selecting one. Keep the UI independent of scheduler APIs.
7. **Build out the OS.** Add a bounded input queue, monotonic deadlines, clock service, sleep policy and fault reporting. Next model touch event translation, a settings store with interrupted-write tests, and an explicit battery/power state model. Add sensors and communications only behind documented interfaces. Do not infer sensor drivers from phone-side decoding.

### RTOS evaluation matrix

| Option | Evidence needed | Acceptance test |
| --- | --- | --- |
| Cooperative C event loop | Reliable monotonic time, bounded display/input latency, idle wake source | Replay input under delayed display completion and quantify worst-case latency |
| [FreeRTOS](https://www.freertos.org/) | Exact supported CPU port, interrupt priorities, context switch implementation, tick and sleep hooks, compatible vendor libraries | Measure task stack high-water marks and queue overflow behavior using the same event traces |
| [Zephyr](https://docs.zephyrproject.org/latest/) | Matching architecture and SoC, board description, clock, pin control, display/input drivers and power management support | Compare native simulation and supported virtual board traces, then review RAM and flash map |
| Vendor RTOS or SDK | Documented, licensed board support, radio ownership, scheduler constraints and reproducible toolchain | Rebuild an official example offline and evaluate whether application code can run through a supported path |

All hardware compatibility decisions remain open. If a mandatory vendor stack owns scheduling, evaluate its supported API first. Compare latency, memory headroom, idle time, license and maintainability using the same workloads. Set numerical budgets only once hardware constraints are documented.

## Implementation milestones

| Milestone | Exit condition | Status |
| --- | --- | --- |
| M0 evidence and SDK | Traceable inventory, no copied private data, original regression suite passes synthetically | Complete for current sources |
| M1 watch UI on host | C clock and stopwatch, input events, sleep transitions, display failure recovery, deterministic rendered frames | Implemented on host |
| M2 virtual OS services | Queue, timer scheduler, storage and power simulations pass overflow, time drift and interrupted-write scenarios | [Host prototype](../docs/ARCHITECTURE.md) tested for overflow, time rollover, temporary file and truncated record recovery. RTC drift and physical storage remain open |
| M3 target selection | Reviewed board, CPU, ABI, boot, memory, panel and toolchain evidence | Blocked by missing technical sources |
| M4 platform port | Implement a board HAL against documented APIs, compile offline and check resource limits and RTOS fit in a qualified simulator | Depends on M3 |
| M5 deployment feasibility | Independent review of stock image, supported application path, complete backup and recovery evidence | Unresolved, no device action authorized |

If no supported deployment path exists, keep OpenPulse OS portable and continue virtual testing. No milestone automatically starts a hardware procedure.
