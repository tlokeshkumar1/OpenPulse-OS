# NSW-63 physical compatibility investigation

**Decision at 7de25bc — host only.** No authenticated release, board observation, vendor recovery procedure or notebook export was supplied. No hardware was connected. The [ledger](evidence.json) stays unconfirmed.

## What identifies this unit?

| Source | Observation | Limit |
|---|---|---|
| Owner's investigation brief, 2026-12-13 | Noise ColorFit Pulse 2 Max, NSW-63, equipment ID 30006, BLE name lark, V1.3.3, Apricot | Search criteria. PCB, region and production variant unknown |
| [Historical report, lines 4–17](../verification_summary.json#L4-L17) | Product, protocol and 1.3.3 agree. Nine live operations were reported | Original fixtures excluded. No model code, BLE name, chip marking or update metadata |
| [Decoder](../openpulse/decoders/device.py#L27-L42), [fixture builder](synthetic_sdk.py#L16-L24), [decoder test](../tests/test_decoders.py#L23) | Response 32 carries nested fields 1 and 2 for version and equipment ID. The fixture explicitly supplies 30006 | Test agreement is circular. This decoder has no SoC, board or OTA route field |
| [SDK constants](../openpulse/constants.py), [product evidence](../docs/HARDWARE.md) | Allowed operations are 32, 33, 112 and 113. Product documentation previously recorded upgrades and single-chip calling | No documented NoiseFit selector, package schema, recovery mode or processor follows from these observations |

Reproduce the identifier inventory with `git grep -inE 'NSW-63|lark|30006' 7de25bc --`. NSW-63 and lark were absent. The numeric hits were documentation, generated data and tests. The [Noise page](https://www.gonoise.com/products/noise-colorfit-pulse-2-max-smartwatch) and [support site](https://support.gonoise.com/) returned HTTP 403 during this review. Product statements above rely on the earlier register. Recovery remains unknown, including whether service-centre intervention is required.

## Next visit, in order

1. With consent, record date, market, label model, About build, hardware revision if visible and NoiseFit platform/version. Compare with an existing redacted identity export. Keep unit identifiers private. Stop on mismatches and split records by revision. Request a revision-linked BOM or existing authorized board images with legible part markings, plus manufacturer package-code documentation. Establish which processor owns the UI versus radio, audio or sensors. Neither an SDK library nor an app CPU architecture identifies the watch.
2. Record any already visible update offer, current and offered versions, release notes and component. Request a vendor-provided release manifest and documented selection rules. For authorized existing NoiseFit reports, trace the device mapping through the selected updater to the release entry with a locator for each step. Keep unrelated provider classes, URLs and shared SDK strings separate. Record actual selectors, region, rollout, board range, base constraint, length, digest, full/delta status and official signature verification result. Never replay requests or start an update. No endpoint is established here.
3. Obtain permission and chain of custody for a vendor-supplied file. Record original hash, byte count, source, date and independent trusted digest. Bind each component to its manifest and board. A delta needs its exact base. A resource pack or companion library cannot identify the UI CPU. For opaque data request the vendor format and an authorized analysis artifact. Do not infer encryption from appearance.
4. Request the revision-specific boot diagram, reset owner, ROM and loader versions, signed image contract, rollback policy, partition table and linker map. Require byte units, aliases, execution permissions, reserved ranges, RAM retention, flash geometry and factory-data ownership. Compare application ELF ranges against the documented address space, accounting for relocation and zero-fill. Resolve discrepancies before selecting a linker script.
5. Ask Noise whether supported original backup covers boot stages, application slots, resources, persistent settings, unique calibration and provisioning. Require documented handling of non-exportable state, a private inventory with independent integrity checks and vendor confirmation of restorability. An update package or phone sync alone is insufficient.
6. Require a written, revision-matched vendor recovery path independent of the running app, supported tools, service eligibility, power prerequisites, rollback restrictions, data loss scope and prior restoration evidence on equivalent hardware. A factory reset alone proves nothing about firmware restoration. If unavailable, keep deployment blocked. This visit involves no pairing, BLE commands, opening, probing, reset, unlocking, writing or recovery trial.

Use the [intake record](INTAKE.md) for each source. Require independent technical corroboration and human review for each ledger answer. Even complete evidence does not authorize deployment.

## Offline analysis and Kaggle interchange

Run from the repository root with Python 3.10+. Either argument can be omitted. Keep paths and results private.

```sh
python3 research/compat.py --report /private/observations.json --artifact /private/release
sh research/port-audit.sh
python3 -m unittest discover -s research/tests
```

Export normalized UTF-8 JSON from Kaggle. No notebook execution, uploads or automatic evidence promotion. This illustrative row records an unresolved question, with empty selectors meaning unknown.

```json
{
  "schema": "openpulse/1",
  "observations": [{
    "source": "app",
    "locator": "replace with report hash and cell or page",
    "identity": {"product":"Noise ColorFit Pulse 2 Max","model":"NSW-63","equipment_id":"30006","ble_model":"lark","firmware":"V1.3.3","protocol":"Apricot"},
    "kind": "route",
    "value": "No selector established",
    "route": {"selectors": {}, "market": "unknown", "app_version": "unknown"}
  }]
}
```

- Include only observed identity keys, using strings. Omit unsupported fields from identity, even when the investigation brief supplies them. Only a leading uppercase V on firmware is normalized. Each row stands alone. Report hash and zero-based index locate private claims without copying text into output. Review competing rows manually.
- Source is one of `sdk app vendor board artifact`. Kind is one of `soc route boot memory driver backup recovery toolchain rtos isa`. Include a precise locator and observation in value (1–512 characters each), optional documented revision. Generic SDK remains generic even with matching labels. A selector subset may be legitimate. Check conflicts and missing fields separately.
- Optional package object requires sha256 (64 hex digits), bytes (positive integer), release and component strings, type (full, delta or unknown), optional base version string. Digest and size refer to the supplied file. Base comparison checks only the requested version. A match cannot authenticate a release. Compare distinct components in separate runs.
- Optional region on memory observations takes integer start and bytes, plus space (virtual or physical). Supply documented byte ranges only. Indices refer to fully contained nonempty ELF load segments in output order. Physical fields may be unused. Containment alone establishes neither a board map nor bootability.
- Reports are limited to 2 MiB and 1–1000 observations. Use stable local regular files up to 128 MiB. ZIP analysis lists declared metadata only, up to 512 entries and 256 KiB of directory. No extraction, CRC verification, split archives or ZIP64 support. Compression and device-tree prefixes are hints. Unrecognized raw files retain size and SHA-256 only.
- ELF checks cover class, byte order, machine, entry, flags and up to 256 program headers. See the [ELF header](https://gabi.xinuos.com/elf/02-eheader.html), [machine registry](https://gabi.xinuos.com/elf/a-emachine.html), [load segments](https://gabi.xinuos.com/elf/07-pheader.html) and [ZIP APPNOTE §4.3](https://pkware.cachefly.net/webdocs/casestudies/APPNOTE.TXT). ISA hints describe the file header only. Require independent vendor CPU, ABI, extensions and component evidence. No inference from random raw bytes. Malformed or unsupported structures may fail intake. Successful parsing is not validation of the entire file.

## Port decision and measured constraints

The [host audit](port-audit.sh) compiles seven JARVIS translation units including virtual services, without SDL or a startup object. GCC 14.2.0 x86_64-linux-gnu at -Os reported 23,127 text, 2,000 data and 0 BSS bytes for the relocatable object. The caller owns state. Undefined symbols were abs, memcmp, memcpy, memmove, memset, snprintf, strchr and strlen. The largest reported single frame was j_draw at 560 bytes, dynamic bounded. These numbers exclude target libraries, nested calls, interrupt stacks and caller buffers. They cannot size the watch.

| Port boundary | Evidence needed and acceptance check |
|---|---|
| Compiler and kernel | Require confirmed UI core, ABI, endianness, FPU options, supported BSP, library licenses and scheduler ownership. Prefer the vendor-supported compiler and existing kernel if required by radio services. Consider a cooperative loop only if documented timing and sleep contracts allow it. Check the eight symbols, startup, map, stack high-water and interrupt budgets on the confirmed toolchain before choosing an RTOS |
| [Display](../firmware/include/pulse.h#L11-L17) | Verify panel ID, bus, reset, offsets, orientation, format, byte order, backlight and power timings. Consume or copy each 480-byte logical row before return. 240 × 284 × 2 × 20 gives 2,726,400 bytes/s at 20 complete redraws per second before overhead. Confirm throughput and retry behavior |
| [Input and time](../firmware/core/runtime.c) | Obtain touch controller ID, transforms, IRQ polarity, button debounce, RTC retention and sleep accounting. Serialize producers outside interrupts, check overflow of the 16-event queue, advance wrapping milliseconds and test wake consumption |
| [Services](../firmware/services/virtual.c) | Identify optical front end, LED safety limits, accelerometer axes, calibration, sample rates, FIFO and power states. Require validated algorithms. Identify audio codec, mic, speaker amp, gain limits, clocks, routing, Bluetooth profiles and buffer ownership. Keep synthetic providers isolated |
| [Persistence](../firmware/storage/prefs.c) | Require vendor-owned allocation distinct from factory regions, endurance, atomic update and power-loss guarantees for the 64-byte record. Preserve calibration. Confirm PMIC, charging and thermal policies before hardware work |

After evidence review, build an offline adapter against documented headers, preserve j_init, j_post, j_run and j_draw contracts, compare render and input fixtures and review the target link map without deployment. No architecture, RTOS, driver, linker address or bootable build is selected.
