# Original clock and stopwatch milestone

For the current runtime see the [JARVIS simulator guide](../docs/JARVIS.md) and [architecture notes](../docs/ARCHITECTURE.md). This page covers the original two-screen regression harness.

The Linux harness supplies synthetic time and input to a C11 UI. It does not emulate a particular processor, bootloader, display controller or Bluetooth radio. There are no device access or firmware deployment targets.

## Build on Linux

From the repository root, with GCC, Make, binutils and the GCC sanitizer runtimes installed, run the following.

```sh
make -C firmware all test sanitize freestanding
firmware/build/op-sim clock firmware/build/clock-preview.ppm
firmware/build/op-sim timer firmware/build/timer-preview.ppm
```

The renderer creates new files exclusively. Choose unused names on subsequent runs. A PPM viewer can display them. The [preview](../research/host-preview.png) shows the same clock and running stopwatch. The [full check runner](../research/check.py) uses temporary output paths and compares each complete PPM to a reviewed hash.

## Hardware abstraction

- **Time and events.** One owner initializes `OpState` with local seconds since midnight and a monotonic millisecond tick. Deliver debounced events serially to `op_step`. Tick differences use unsigned subtraction across wrap. At most one wrap may occur and the elapsed interval must be less than 2³² ms. A future board adapter must account for time spent asleep and supply clock correction.
- **Navigation.** `OP_NEXT` toggles clock and stopwatch. `OP_SELECT` starts, pauses or resumes the stopwatch. `OP_RESET` resets only a stopped stopwatch. At 99:59.999 it holds until reset. `OP_SLEEP` or 15 seconds (`OP_IDLE_TIMEOUT_DEFAULT_MS`) without input requests screen off by default. Call `op_set_idle_timeout` to disable auto-sleep with `0` (`OP_IDLE_TIMEOUT_OFF`) or configure extended durations (for example `150000u` ms or up to `UINT32_MAX`). Explicit `OP_SLEEP` remains active even when auto-sleep is disabled. The first input wakes without triggering its normal action. The stopwatch continues while the screen is off.
- **Output.** Call `op_present` after processing input or time. Unchanged screens skip display work. The power callback must be idempotent. The scanline callback consumes 240 logical RGB565 words synchronously. A future DMA adapter must copy or finish before returning. On any failure the frame stays dirty for a full retry. The caller must bound retries and back off on persistent failures. A single failed transfer can leave a partial image.
- **Ownership.** No allocation, file I/O, wall-clock reads, interrupts, RTOS calls or BLE operations in the core. The host sink and tests supply callbacks. Keep bus conversion, touch coordinate mapping, power sequencing and interrupt handling outside the renderer. Do not invoke it from an interrupt.
- **Remaining interfaces.** Before a board port, define explicit error, timeout and unavailable states for input, RTC, power and storage adapters. A simulated power flag measures neither current nor battery life.

## Host measurements and limits

One RGB565 row is 480 bytes. A full 240 × 284 frame would be 136,320 bytes. At ten full frames per second the raw pixel payload would be 1,363,200 bytes per second before bus overhead. The simulator repaints complete frames on visible changes. Measure the real display interface before deciding between partial updates, a line buffer, DMA or a framebuffer.

With GCC 14.2.0 on Linux x86-64, `-Os -ffreestanding -fno-builtin` produced 451 and 1,875 bytes in the respective `size` text columns for core and display. No undefined symbols appeared in either object. The compiler reported 576 bytes for the `op_present` stack frame alone, excluding callees, callbacks, interrupts and scheduler overhead. These host values cannot establish target RAM, flash or timing requirements.

The eight C cases cover invalid input, time rollover, idle and wake events, configurable idle timeouts, stopwatch limits, repaint suppression, power and row failures, and 2,000 deterministic event transitions. The sanitizer run repeats the same cases. The two frame hashes complement the state tests. Inspect changes visually before revising reference hashes.
