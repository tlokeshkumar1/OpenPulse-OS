# OpenPulse OS

OpenPulse OS aims to run custom embedded software on the **Noise ColorFit Pulse 2 Max**. This tree currently supports host simulation and evidence collection. No chipset, board support package, bootable image, stock backup or recovery path has been verified.

![Host-rendered clock and stopwatch](research/host-preview.png)

These two 240 × 284 frames come from portable C with synthetic time and input. The display dimensions come from [Noise’s product specification](https://www.gonoise.com/products/noise-colorfit-pulse-2-max-smartwatch). RGB565 is a simulator convention.

- [Firmware investigation and implementation roadmap](research/ROADMAP.md)
- [Evidence register](research/evidence.json) and [evidence intake form](research/INTAKE.md)
- [Portable core, display contract and host builds](firmware/README.md)
- [Last host verification](research/host-results.json)

## Run the offline checks

Use Linux with Python 3.12, venv, GCC, GNU Make, binutils, AddressSanitizer and UndefinedBehaviorSanitizer. Run from the repository root. Installation needs a package index. Tests run without network access or Bluetooth.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python research/review.py
python research/check.py
```

The check runner regenerates missing synthetic SDK fixtures, checks evidence consistency, runs the original SDK suite and research tests, builds and exercises the C simulation twice, inspects freestanding host objects and compares both rendered frames with SHA-256 references. It emits a JSON summary on success. Keep private artifacts outside the checkout. No command in this workflow connects to a watch.

## Supporting SDK v0.1.0

The read-only Apricot SDK lives in `openpulse/`. [The earlier workspace summary](verification_summary.json) reports 193 offline tests, nine live operations and six fitness categories. Those live results have not been reproduced here. The original personal captures are absent. Regression fixtures derive only from existing test assertions, including placeholder identifiers. They are not observations of a physical device.

```sh
python research/synthetic_sdk.py
python -m unittest discover -s tests
```

The generator refuses to replace differing files. Run it in a clean checkout if your local tests use private fixtures. Keep the SDK allowlist intact. Do not send command 115, unknown requests or firmware commands.
