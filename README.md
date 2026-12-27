# OpenPulse OS — JARVIS Edition

A portable C11 watch runtime and native SDL2 simulator for research toward the Noise ColorFit Pulse 2 Max. The physical board, stock recovery path and deployment format remain unverified. **This repository builds host software only. No smartwatch installation has been attempted.**

[NSW-63 physical investigation, blockers and offline tools](research/PHYSICAL.md)

[Track A · Offline watch-face editor, Windows setup and eight samples](watchfaces/README.md)

## JARVIS Edition gallery

These **48 previews** cover all 38 simulator pages, including eight Home watch faces and four launcher grids. The assistant, health readings, payments and SOS actions are simulated. See the [simulator guide](docs/JARVIS.md) for controls and limitations.

### Watch faces and launcher

![JARVIS, Ultra, Classic, Minimal, Rings, Matrix, Retro and Photo faces above all four launcher grids](docs/jarvis-0.png)

### Controls, assistant and everyday apps

![Controls, Notices, Widgets, Health, Locked, JARVIS assistant, Faces, Settings, Reply, Calc, Notes and Agenda](docs/jarvis-1.png)

### Tools and system settings

![Tap Game, Wallet, Route, PC, Lights, Dev, Install, Rules, Battery, SOS, Privacy and Themes](docs/jarvis-2.png)

### Face design, time, fitness and phone controls

![Design, Stopwatch, Timer, Alarm, Breathe, Workout, Music, Weather, Camera, Find, Call and Step Tile](docs/jarvis-3.png)

## Face Studio previews

These eight 240 × 284 designs use synthetic data from the offline editor. Compatibility with the physical watch is unverified.

![Top row showing JARVIS, Ultra, Classic and Minimal. Bottom row showing Fitness, Matrix, Retro and Photo.](watchfaces/samples/gallery.png)

## Launch the simulator

On a Linux desktop with GCC, GNU Make and SDL2 development files installed, run these commands from the repository root.

```sh
make -C firmware desktop
./firmware/build/jarvis
```

Tap the clock to browse apps. Drag down for controls, up for notifications, left for widgets or right for health. Press B to toggle a simulated phone link, then N for a synthetic notification. Escape returns home. For headless verification use `make -C firmware smoke`.

- [Simulator guide and 20-feature status matrix](docs/JARVIS.md)
- [Original feature parity](docs/PARITY.md)
- [Architecture, platform interfaces, resource budgets and phone service contracts](docs/ARCHITECTURE.md)
- [Hardware evidence and compatibility tracker](docs/HARDWARE.md)
- [Firmware investigation and implementation roadmap](research/ROADMAP.md)
- [Evidence register](research/evidence.json) and [evidence intake form](research/INTAKE.md)
- [Original clock and stopwatch milestone](firmware/README.md)
- [Last host verification](research/host-results.json)

## Run the offline checks

Use Linux with Python 3.12, venv, GCC, GNU Make, binutils, SDL2 development headers and sdl2-config, AddressSanitizer and UndefinedBehaviorSanitizer. Run from the repository root. Installation needs a package index. Tests run without network access or Bluetooth.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python research/review.py
python research/check.py
```

The check runner regenerates missing synthetic SDK fixtures, checks evidence consistency, runs the original SDK suite and research tests, builds and exercises the C simulation twice, inspects freestanding host objects and compares the original two rendered frames with SHA-256 references and runs the JARVIS and SDL tests. It emits a JSON summary on success. Keep private artifacts outside the checkout. No command in this workflow connects to a watch.

## Supporting SDK v0.1.0

The read-only Apricot SDK lives in `openpulse/`. [The earlier workspace summary](verification_summary.json) reports 193 offline tests, nine live operations and six fitness categories. Those live results have not been reproduced here. The original personal captures are absent. Regression fixtures derive only from existing test assertions, including placeholder identifiers. They are not observations of a physical device.

```sh
python research/synthetic_sdk.py
python -m unittest discover -s tests
```

The generator refuses to replace differing files. Run it in a clean checkout if your local tests use private fixtures. Keep the SDK allowlist intact. Do not send command 115, unknown requests or firmware commands.
