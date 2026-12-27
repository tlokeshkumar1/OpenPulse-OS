# JARVIS Edition simulator guide

JARVIS Edition runs as a native Linux desktop process. It models a small watch screen and a single connected phone. **SIM means synthetic** throughout. No device transport, data upload, external model, account, paired phone, payments or emergency service is involved. Do not rely on its health, clock or SOS demonstrations in real situations.

![Simulator output for eight faces, launcher, control centre, health and assistant](jarvis.png)

## Run

On Debian or Ubuntu, install the host dependencies. From the repository root run the following.

```sh
sudo apt-get install build-essential binutils libsdl2-dev python3-venv
make -C firmware desktop
./firmware/build/jarvis
```

No Python or network connection is required for the native desktop build after installing those packages. Close the window to exit. A local **240 × 284 BMP** can be supplied using `--photo /path/to/file.bmp`. Use only a trusted image you own. The simulator keeps it in memory for that session. Select Photo from Faces to see it. Without a file the photo face uses a generated twilight landscape. Avoid combining private photos with frame export.

## Controls

| Action | Result |
|---|---|
| Click or tap the home face | Open the launcher. Swipe sideways or tap the page dots for more apps |
| Drag down, up, left or right from home | Control centre, inbox, widgets or health. Arrow keys perform the same gestures |
| Tap a screen header or press Escape | Home. Swipe up to release the screen lock first |
| Space or Enter | Simulated physical button. Configure its home action in Settings. From an app it returns home |
| B, N, C | Toggle virtual phone link, inject a synthetic WhatsApp message, inject a call. The last two require a link |
| S, R | Sleep, raise wrist. Wake consumes the first input. Raise can be disabled |
| Minus, Equals | Decrease or increase simulated charge. At zero restore charge before waking |
| Notes and Calc | Printable keys are reserved for editing. Use Escape to leave. Calculator supports touch. Notes uses left and right arrows on the third row to cycle letters and the centre to insert |

**Try a reply.** Press B then N, swipe up from home, open the message and tap Permission. Enable access and tap Return. Choose a preset and tap Send Demo within 60 seconds of arrival. A disconnect invalidates the reply. This only sets a simulated result. No WhatsApp credentials or third-party APIs are used.

**Try a custom face.** Open Faces and tap Next Face. Design cycles the widget, palette, clock and date format. View Face shows the result. Turn on Saver in Controls to freeze decorative motion. The eight faces are JARVIS dial, Ultra, Classic, Minimal, Rings, Matrix, Retro and Photo. Ring targets are arbitrary visualization constants for synthetic steps, duration and standing raw values. They are not recommended goals.

**Try the tile.** Open Install and install the 64-byte step tile manifest. Open Tile and grant step access via Permission. Return and read steps. Uninstalling removes that grant. No external code runs.

The SDL preference directory is normally under `~/.local/share/OpenPulse/JarvisSim/` on Linux. The simulator writes a single versioned `prefs.v1` file with settings, grants and a short plaintext demo note. Use synthetic text only. The lock screen suppresses interaction and notification text, but provides no authentication.

## Twenty additional features

Each row describes the implemented prototype and its boundary.

| # | Feature | What works in the simulator | Remaining dependency |
|---|---|---|---|
| 1 | JARVIS | Cycle preset queries and request a canned response | Authorized phone inference and consent |
| 2 | Animated faces | Dial and Matrix motion, eight styles, low power throttling | Real panel timing and power budget |
| 3 | App launcher | Four pages of circular icons, touch selection, active view lifecycle | Touch and button drivers |
| 4 | Control centre | Link, quiet mode, brightness, saver and lock | Panel, haptic and radio adapters |
| 5 | WhatsApp replies | Expiring single-use action, three preset choices | OS-provided reply action on a supported phone |
| 6 | Calculator and notes | Bounded unsigned arithmetic, integer division, one 20-character persistent note | Secure storage for private use |
| 7 | Calendar and reminders | Simulated event sync and one-minute reminder | Calendar provider, recurrence and time zones |
| 8 | Mini game | Tap a moving target for a session score | More games optional |
| 9 | UPI receiving and QR wallet | Switch between two genuine QR encodings of **non-payment demo text** | No UPI URI, payment address, transfer or verification. Needs a validated receiving payload from the user’s payment provider |
| 10 | Navigation | Advance through synthetic turn directions | Phone GPS and routing |
| 11 | PC remote | Toggle virtual playback | Authenticated phone relay to a paired PC |
| 12 | Smart home | Toggle a virtual desk lamp | Authorized phone home integration |
| 13 | Developer mode | Dev view shows state size, frames, dropped events, denials and faults | No privileged debug access |
| 14 | App installation | One fixed declarative tile with slot, byte and permission checks | No arbitrary packages, executable loader or sandbox |
| 15 | Automation | Choose nightly DND from 22:00 until 07:00 or widgets on phone link | One active rule, no scripting |
| 16 | Battery analytics | Charge, simulated drain, active and sleeping duration | Needs calibrated power model and hardware measurements |
| 17 | SOS | Permission, linked session and two taps within five seconds | No real alert, contact or call |
| 18 | Privacy | Per-capability grants, revoke-all, session invalidation and screen lock | Requires authenticated user and secure storage on a real platform |
| 19 | Themes | Four accent palettes | No panel color calibration |
| 20 | Face designer | Cycle data widget, colors, time and date format | Fixed layouts, no downloaded templates |

## Verify and inspect

```sh
make -C firmware jarvis-test jarvis-sanitize smoke
out=$(mktemp -d)
SDL_VIDEODRIVER=dummy firmware/build/jarvis --frames "$out"
```

The frame command creates 45 new BMPs without overwriting existing files. The first eight are faces. The rest follow the screen enum. The simulated clock starts at 10:09:42 on December 13, 2026. The smoke traversal also exercises mouse and key adapters, a synthetic link, notification delivery, preference replacement, an orphan temporary file and a truncated record. The full [host check](../research/check.py) repeats the render with a generated BMP as its photo input.

The QR bitmaps are checked in so the host build has no QR library dependency. To reproduce them with Python, install `qrcode==8.2` in a virtual environment and run `python simulator/fixtures/qr.py`. The strings are `DEMO UPI NO PAYMENT` and `DEMO WALLET TICKET`.
