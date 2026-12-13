# OpenPulse Face Studio · Track A

A standalone desktop design tool for the [native JARVIS project](../README.md). The provisional canvas is 240 × 284. The Noise ColorFit Pulse 2 Max, equipment ID 30006, V1.3.3 and Apricot are research targets. All measurements are synthetic. **No device compatibility or installation support is claimed.** The editor has no Bluetooth, OTA or firmware functions.

![Eight synthetic watch previews](samples/gallery.png)

| Top row | [JARVIS](samples/JARVIS.png) | [Ultra](samples/Ultra.png) | [Classic](samples/Classic.png) | [Minimal](samples/Minimal.png) |
|---|---|---|---|---|
| Bottom row | [Fitness](samples/Fitness.png) | [Matrix](samples/Matrix.png) | [Retro](samples/Retro.png) | [Photo](samples/Photo.png) |

These layouts adapt the [native motifs](../firmware/watchfaces/faces.c). Fitness uses activity rings. Photo starts with a generated twilight landscape. Rings, cards and landscape are painted into the background. Replacing it removes those decorations. Clock, readouts and labels are individual layers. Classic uses a single movable analog dial.

## Start on Windows

Install 64-bit CPython 3.12 from [python.org](https://www.python.org/downloads/windows/) with Tcl/Tk, pip and the Python launcher enabled. Download this branch and extract it. In PowerShell, change to the repository root (the folder containing watchfaces). Run the following once.

```powershell
py -3.12 -m venv watchfaces\.venv
.\watchfaces\.venv\Scripts\python.exe -m pip install -r watchfaces\requirements.txt
```

For every launch, from the same folder, run

```powershell
.\watchfaces\.venv\Scripts\python.exe -m watchfaces
```

No activation script or SDK installation is required. Only dependency installation needs network access. For an offline PC use a matching Windows and Python environment to run `py -3.12 -m pip download -r watchfaces\requirements.txt -d wheels` elsewhere, copy wheels alongside the checkout and add `--no-index --find-links wheels` to the install command. If Tk fails, run `py -3.12 -m tkinter` and repair Tcl/Tk with the Python installer. On Linux use Python 3.12 with Tk, install the same requirements in a virtual environment and run `python -m watchfaces`.

## Edit and export

1. Select a design and click **New preset**. Click a layer in the preview or list. The topmost rectangle wins. Drag to move or edit integer centre coordinates. Click **Apply changes** after editing fields and before changing selection. The blue outline stays out of exports.
2. Add, remove, raise or lower layers. Font and size affect text. Colour accepts #RRGGBB. Only label layers display custom text. Analog size sets diameter and colour controls the ticks and second hand. Use **Background** to centre-crop a local JPEG or PNG (16 MiB, 20 MP maximum). Use opaque images. Keep personal images and projects private.
3. Preview starts at 10:09:36 on 13 December 2026. **Local clock** uses desktop time and date. Health, battery, activity and decorations remain fixed. Layout validation checks demo and current frames, allows overlap and falls back to demo if a live frame exceeds bounds.
4. **Save as** stores an editable project. **Open** restores it at demo time. **Export** writes a single output per action. PNG captures the RGB frame. Little and Big write headerless RGB565 with high red bits, six green bits and low blue bits, top row first, left to right, exactly 136,320 bytes. Word byte order is selectable for experiments only.
5. **Inventory** saves JSON with byte counts, MD5 for comparison and SHA-256 for the background PNG, referenced fonts, sorted compact layer JSON, preview PNG and both raw variants. Resources are calculated in memory. Turn local time off for matching hashes across separate exports. Hashes do not establish authenticity.

## Project and inspection contracts

The UTF-8 project limit is 512 KiB. Version `openpulse.face/1` fixes the canvas. Root keys are format, name, background (base64 RGB PNG), and layers (1–48 in back-to-front order). Each layer has kind, x, y, size, color, font and label. Text sizes span 6–160 px and analog diameters 24–240 px. Labels use up to 48 printable ASCII characters. Fonts are ASCII subsets of DejaVu Sans Bold, Sans Mono and Serif generated with fontTools pyftsubset U+0020–007E. See [license](fonts/LICENSE). No file paths or executable content are resolved from projects.

```python
from watchfaces import engine
from watchfaces.designs import design

project = design("Ultra")
engine.save(project, "ultra.json")
engine.render(engine.load("ultra.json")).save("preview.png")
```

Use `python -m watchfaces.inspect_template path/to/authorized.json` for a read-only structural survey of local JSON. It reports hashes, node count, depth and counts of recognized generic field names. It ignores referenced files and never extracts archives. Limits are 256 KiB, 8,192 nodes, depth 24, 128 characters per key and 4,096 per string. Duplicate keys and non-finite numbers are rejected. The [TemplateAdapter protocol](inspect_template.py) accepts explicitly supplied trusted Python implementations after structural checks. No plugin is loaded from data.

The supplied ZH SDK research summary describes digital and analog JSON plus separate background, number, pointer, widget and preview resources. This is SDK-level context only. Before designing a device adapter, obtain an authorized sample set tied to this exact model, revision and build, its JSON schema, component IDs, font and position semantics, resource numbering, digest scope, size limits, pixel packing, compression, transparency and preview constraints. Require official compatibility evidence and known-good offline reference outputs. No proprietary source or Noise package encoder is included.

## Verification

Use the virtual environment's Python from the repository root. The GUI suite needs a display. Regeneration overwrites the checked-in samples, so review the diff independently.

```sh
python -m unittest watchfaces.test_engine
python -m unittest watchfaces.gui_checks
python -m watchfaces.designs
```

Golden images compare decoded pixels using the pinned Pillow version and bundled fonts. FreeType build differences may change rasterization. The editor uses the same renderer as exports.
