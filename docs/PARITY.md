# Original watch feature audit

Use the [source key](HARDWARE.md). **Reported** means historical SDK retrieval supported by the summary and decoder source. **Documented** means a product feature in N. **Assumed** denotes an unconfirmed requirement. The host can only model behavior. No native hardware feature has been verified by this work.

| Original capability | Evidence class | JARVIS host scope |
|---|---|---|
| Heart rate and blood oxygen | Reported S/C, documented N | Synthetic samples. SDK units remain candidates and zero heart-rate samples are missing |
| Stress | Reported S/C, documented N | Synthetic index, no medical interpretation |
| Sleep | Documented N | Synthetic duration |
| Steps | Reported S/C, documented N | Virtual step counter |
| Calories and distance | Reported activity fields C, documented N | Raw sample values, unknown scale |
| Standing and activity duration | Reported S/C | Synthetic raw values |
| Sports and workouts | Documented N | Elapsed workout prototype, no sport classification |
| Breathing | Documented N | Timed prompts |
| Bluetooth calling | Documented N | Call event only. Voice, pairing and audio unsupported |
| Caller notification and rejection | Documented N | Local synthetic event and simulated rejection |
| Smartphone notifications | Documented N | Local bounded inbox |
| Alarm, timer and stopwatch | Documented N | Virtual deadlines and stopwatch |
| Music and camera controls | Documented N | Simulated phone requests |
| Weather | Assumed for this revision | Simulated phone forecast |
| Find phone | Documented N | Simulated request |
| DND and smart DND | Documented N | Manual quiet mode and scheduled rule |
| Brightness and vibration | Documented N | Virtual brightness and haptic event counter |
| Wake gesture | Documented N | Configurable synthetic raise event |
| Battery management | Documented N | Modeled charge, idle and low power. No charge controller |
| Custom and animated watch faces | Documented N | Eight native designs. Vendor cloud formats unsupported |
| Standalone GPS | Unsupported per N FAQ | Simulated phone route only |

Product features do not authorize new BLE commands. No original test or SDK file is changed.
