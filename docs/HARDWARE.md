# JARVIS hardware compatibility register

All results below concern the Noise ColorFit Pulse 2 Max product family. The exact unit revision is unknown. This extends the [evidence ledger](../research/evidence.json) and [research procedure](../research/ROADMAP.md). No unit was connected. No board schematic, teardown, factory firmware, complete backup, stock recovery manual or target build metadata was present at the SDK baseline.

**Sources** — N is [Noise’s specification and FAQ](https://www.gonoise.com/products/noise-colorfit-pulse-2-max-smartwatch) reviewed 2026-12-13. S is the [historical report](../verification_summary.json). C is the [SDK command contract](../openpulse/constants.py) and [response models](../openpulse/models). I is the Git inventory of main at 7761b59. Confidence applies to the stated observation, never to unlisted implementation details.

| Area | Finding and evidence | Confidence | Required verification before a board port |
|---|---|---|---|
| Identity | S reports Apricot 1.3.3 firmware, C exposes an equipment ID. 30006 is user-reported | Historical report | Exact board revision, sanctioned BOM or existing dated board photos |
| SoC and CPU | I has no markings or instruction set evidence. N advertises single chip calling | Unknown | Match part markings to manufacturer documentation, identify application core, ABI, extensions, endianness |
| RAM and flash | No sizes or addresses in I | Unknown | Revision-specific memory documentation, reserved ranges, persistence geometry |
| Display | N specifies 1.85-inch 240 × 284 TFT LCD | High for product | Panel part, bus, pixel order, orientation, reset and timing. Simulator RGB565 is a choice |
| Touch | N specifies full touch | High for function | Controller, interrupt and coordinate mapping |
| Accelerometer | N specifies presence | High for function | Exact part, sample format and power states |
| Optical sensors | N lists heart rate and SpO2. S reports fitness retrieval | High for features, unknown implementation | Optical front end, calibration and validated algorithm. BLE records cannot establish raw sensor accuracy |
| Bluetooth | N lists BT 5.3 and calling. S reports BLE reads | High for functions | Radio ownership, supported profiles, coexistence and stack license |
| Audio | N advertises wrist calling | Indirect for hardware | Microphone, speaker, codec and audio routing documents |
| Haptics | N describes adjustable vibration | High for function | Actuator, driver and safe limits |
| Battery and charging | N lists 300 mAh and charging cable | Product claim | Battery revision, PMIC, thermal limits, charge and gauge ownership |
| RTC | I has no RTC details | Unknown | Clock sources, retention, drift, wake timers |
| Bootloader | No reset path in I | Unknown | Vendor boot specification, application contract, trust and rollback requirements |
| OTA | N advertises upgrades. C only allows 32, 33, 112 and 113 | Feature documented, format unknown | Authentic release, version, board scope, complete vs delta, official verification |
| Debug | No debug interface identified in I | Unknown | Vendor-supported diagnostics and documentation |
| Backup and recovery | Neither demonstrated in S or I | Unknown | Supported complete original backup including unique calibration and independently tested vendor recovery for the revision |

The FAQ explicitly excludes integrated GPS. Wi-Fi, NFC and cellular are unverified. No target driver, chipset family, address, RTOS or target compiler is selected. Keep all board operations disabled until the board, ISA, memory map, package authenticity, boot policy, complete original backup and tested recovery are independently established. Require a separate authorized deployment decision even then. No reset, unlock, probe, flash, signature bypass or OTA path is part of this project phase.
