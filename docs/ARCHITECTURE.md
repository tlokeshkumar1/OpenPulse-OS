# Embedded architecture and port boundaries

## Execution model

The current runtime is a cooperative watch shell with a single owner of `Jarvis`. The host supplies time, events, display callbacks and storage. The same C code owns screens and application state in both SDL and the native test harness.

| Layer | Source | Contract |
|---|---|---|
| Platform | [simulator/main.c](../simulator/main.c) | SDL video, logical pointer coordinates, button mapping, host milliseconds, local date at startup, optional BMP and file I/O |
| HAL | [pulse.h](../firmware/include/pulse.h), [jarvis.h](../firmware/include/jarvis.h) | Idempotent display power and synchronous row consumption. Typed input, time, notice and power events. Hardware ports must translate to these contracts |
| Scheduler | [runtime.c](../firmware/core/runtime.c) | Process elapsed time, idle, battery, samples, deadline alarms and reminders, then queued events. Coalesce redraws |
| Services | [virtual.c](../firmware/services/virtual.c) | Deterministic health snapshots and mock capability requests. Replace the virtual providers during a qualified port |
| Storage | [prefs.c](../firmware/storage/prefs.c) | Versioned 64-byte record with CRC32 and bounded fields. Host creates a unique temporary file, flushes, syncs and renames. Invalid records leave defaults unchanged |
| Applications | [apps.c](../firmware/apps/apps.c) | In-process lifecycle, menu actions and settings. One foreground view. Opening another clears its transient state. Only explicit system timers and the stopwatch/workout continue |
| Graphics | [paint.c](../firmware/graphics/paint.c), [screens.c](../firmware/ui/screens.c), [faces.c](../firmware/watchfaces/faces.c) | Integer primitives, bitmap alphabet, native 240 × 284 layouts and scanlines. No graphics toolkit calls from the application |

The FIFO holds 16 events. Overflow rejects the newest and increments a diagnostic counter. The caller must serialize producers. Never call it directly from an ISR. A future port needs a platform queue or interrupt-safe handoff, bounded task execution and input debouncing. The core accepts a wrapping 32-bit monotonic millisecond clock with less than one wrap between updates. Gregorian dates advance at midnight. The host initializes local time once. Time zone changes, wall-clock drift correction, RTC retention and deadline restoration after a restart remain open.

The display driver consumes one 480-byte logical RGB565 row synchronously. A transfer failure leaves the screen dirty and increments the failure counter. Native tests retry. The SDL executable exits on a failed display operation. Future DMA must own the copied data until completion. The host framebuffer uses 136,320 bytes and an optional photo adds another frame. No target framebuffer requirement follows from these allocations.

### Resource controls

Override build-time values with `CPPFLAGS` and force a rebuild when changing flags. For example, `make -B -C firmware desktop CPPFLAGS='-DJ_MAX_FPS=15 -DJ_ANIMATION_FPS=5 -DJ_IDLE_SECONDS=20'`.

| Setting | Default | Meaning |
|---|---:|---|
| J_MEMORY_BYTES | 4096 | Static upper bound for the state object, excluding stack, code, host buffers and libraries |
| J_APP_BYTES | 256 | Foreground scratch limit and maximum declared tile budget |
| J_MAX_FPS | 20 | Normal display submission cap |
| J_ANIMATION_FPS | 10 | Maximum scheduled animation rate, capped by the submission limit |
| J_IDLE_SECONDS | 30 | Normal sleep timeout |
| J_BACKGROUND_MS | 5000 | Synthetic sensor sample interval |

At 15 percent charge or below, or with Saver enabled, synthetic sampling takes four times as long, animation stops, submission is capped at two frames per second and idle timeout is eight seconds. Power analytics use elapsed host time and weighted brightness. The model is illustrative. It cannot predict wrist runtime. The simulator does not model hardware suspend currents, interrupts, brownouts or charging safety.

On Linux x86-64 with GCC 14.2 the SDL harness reported 592 bytes of runtime state. A separate host relocatable build at `-Os -ffreestanding` reported 23,115 text bytes, 2,000 data bytes and zero BSS for the JARVIS C modules. It still needs standard C memory, string, formatting and integer utility routines. These values exclude legacy prototypes, SDL and host I/O. Measure target stack high-water marks, linked image, transfer bandwidth and idle consumption with a verified board toolchain.

### Graphics and RTOS choices

The current renderer is deterministic and avoids a full embedded framebuffer, heap and font loader. Its cost is repeated per-row geometry and formatting. LVGL remains a candidate for focus, accessibility, international text and widget reuse. Compare a partial-buffer LVGL build with this engine on identical traces once memory, transfer limits and font requirements are known. Measure stack, heap peak, frame latency and flush time before switching.

Keep scheduler interfaces independent of kernel primitives. See the [RTOS matrix](../research/ROADMAP.md) for FreeRTOS, Zephyr, cooperative and vendor options. No CPU-specific startup, register definition, linker script, radio stack or RTOS port is selected.

## Phone service boundary

The executable contains no network, BLE command, phone SDK or inference path. `j_request` binds each operation to its owning foreground page, checks wake/lock state and its grant, and requires a simulated link for every remote operation. The local tile separately requires an installed slot and step permission. A local flag or CRC cannot establish security against an untrusted process. Third-party code must never run in this shared state.

A future phone relay must require explicit pairing and authenticated encryption, bind each operation to a short-lived session and client identity, enforce per-operation consent on both ends and reject unknown types. Use bounded messages containing a version, session ID, increasing request ID, operation, expiry and typed payload. Reject duplicate, expired, mismatched or malformed responses. Disconnect cancels pending operations. Display pending, refused, offline and acknowledged outcomes separately. Never auto-retry external side effects. Do not log sensitive payloads or include credentials on the watch.

| Operation | Minimal phone-side contract |
|---|---|
| JARVIS | A selected prompt and consent scope produce a bounded text response. Keep inference and provider authentication on the phone. No health data sharing by default |
| Route and weather | Phone owns location permission. Return only a maneuver, remaining distance or coarse forecast plus freshness time |
| Notification reply | Phone issues an opaque expiring action for one notification. Send only the chosen preset after a tap. Use a supported OS reply action. Withdraw it on dismissal or link loss |
| Calendar | Read-only redacted event title and time window. Keep contact lists and account secrets off the watch |
| PC, lights, media, camera and find | Bind a previously authorized endpoint and enumerated command. No arbitrary text commands, URLs, shell execution or device discovery |
| Call rejection | Require an active matching call and phone platform authorization. No audio transport assumed |
| SOS | Require explicit confirmation, configured recipients and phone-side authorization. Report failure if unacknowledged. The simulator never contacts anyone |

The Python Apricot SDK remains a separate read-only research tool. No command is repurposed for a service, setting, firmware transfer or application installation.
