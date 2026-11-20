# AirOS — Touchless Gesture Control Prototype

**AIR Touch | Founder: Neetesh Shivhare**

AirOS is a Windows desktop prototype that adds a camera-based, touchless interaction layer to a compatible computer or Windows tablet. This test build uses hand tracking to move a virtual cursor and trigger selected desktop actions without touching the display.

> **Compatibility:** This Python build targets Windows 10/11 desktops, laptops, and Windows tablets with a working camera. It is **not** an Android or iPadOS app. Those platforms require a separate native implementation.
>
> **Prototype status:** This is a test build, not a certified or production-ready accessibility, medical, or safety system. Camera quality, lighting, device performance, and hand position affect recognition. The code has been syntax-checked; it has not been validated on every hardware model.

## Included features

- Camera-based, single-hand tracking using MediaPipe.
- Virtual cursor mapped to the Windows desktop with adaptive smoothing.
- **Air Tap** click gesture using landmark depth movement, filtering, confirmation frames, and cooldown.
- **Pinch drag/drop:** bring thumb and index finger together to begin holding; open the pinch to release.
- **Two-finger vertical scrolling:** raise index and middle fingers while keeping the ring finger down, then move the hand vertically.
- Optional on-screen keyboard.
- Drawing overlay and drawing-color gesture.
- Optional hand-landmark display.
- Transparent, topmost Tkinter overlay with on-screen controls.

## Requirements

- Windows 10 or Windows 11.
- Python 3.10 or 3.11 recommended.
- Webcam or integrated camera accessible to OpenCV.
- Adequate, even lighting; keep the hand fully inside the camera view.
- A mouse/keyboard available for recovery and normal Windows use.

## Setup

1. Download or clone this repository to the Windows device.
2. Open **PowerShell** in the project folder.
3. Confirm Python is installed:

   ```powershell
   py --version
   ```

4. Create and activate a virtual environment:

   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, either use Command Prompt:

   ```bat
   .venv\Scripts\activate.bat
   ```

   or run the Python executable in `.venv` directly.

5. Install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

6. Run AirOS:

   ```powershell
   python airos_main_tablet_test.py
   ```

## First-run checklist

1. Close sensitive documents and save any open work.
2. Place the Windows tablet/laptop on a stable surface.
3. Allow camera access if Windows asks.
4. Start with a simple test window such as Notepad.
5. Sit about **40–60 cm** from the camera as an initial starting point.
6. Keep the hand visible and avoid strong backlighting.
7. Test in this order: cursor movement, scrolling, pinch drag/drop, Air Tap, then keyboard/drawing controls.
8. Use the **EXIT** control at the bottom-right of the overlay to close AirOS.

## Gesture guide

| Action | Gesture |
|---|---|
| Move cursor | Move the tracked hand within the camera frame. |
| Air Tap / click | Raise the index finger, push it slightly toward the camera, then release. A short confirmation/cooldown is used to reduce accidental clicks. |
| Drag and drop | Bring thumb and index finger together to start a hold; separate them beyond the release threshold to release. |
| Scroll | Raise index + middle fingers while ring finger remains down; move the hand up/down. |
| Show/hide landmarks | Use the hand/landmark overlay control. |
| Show/hide keyboard | Use the **KEYS** overlay control. |
| Drawing mode | Use the drawing overlay control; move the hand to draw. |
| Exit | Use **EXIT** at the bottom-right. |

Gesture recognition is approximate. If a gesture does not trigger reliably, adjust the configuration constants near the top of `airos_main_tablet_test.py` and test one variable at a time.

## Sensitivity tuning

The main values are grouped in the **CONFIGURATION** section near the top of the Python file:

- `SCROLL_DEADZONE`: lower values respond to smaller movements; too low may cause drift.
- `SCROLL_GAIN`: higher values increase scroll distance for the same hand movement.
- `SCROLL_MAX_STEPS_PER_FRAME`: caps a single frame's scroll step to avoid sudden jumps.
- `PINCH_START_DISTANCE`: lower values require a tighter pinch to start dragging.
- `PINCH_RELEASE_DISTANCE`: higher values require a wider opening to release; keep it greater than the start distance.
- `AIR_TAP_PUSH_THRESHOLD` and `AIR_TAP_RELEASE_THRESHOLD`: tune depth-motion detection. Camera and MediaPipe depth estimates vary, so do not copy values blindly between devices.
- `AIR_TAP_CONFIRM_FRAMES`: more frames can reduce accidental taps but may make clicks feel slower.
- `AIR_TAP_COOLDOWN`: increase to prevent repeated clicks; decrease carefully if taps feel too slow.

Change one or two values at a time and keep a record of the results for each device.

## Troubleshooting

**Camera could not be opened**
- Close other apps using the camera.
- Check Windows Settings → Privacy & security → Camera.
- Try another `CAMERA_INDEX` value (for example, `1`) in the configuration.
- Confirm the camera appears in Windows Camera.

**`ModuleNotFoundError`**
- Activate the virtual environment and run `pip install -r requirements.txt` again.
- Confirm the terminal is using the intended Python interpreter.

**Cursor is jittery**
- Improve lighting, keep the hand in view, and reduce background movement.
- Adjust the smoothing constants gradually. Stronger smoothing can reduce jitter but adds latency.

**Scroll is too sensitive / not sensitive enough**
- Adjust `SCROLL_GAIN` first, then `SCROLL_DEADZONE`.
- Keep the hand pose stable before moving vertically.

**Pinch drag starts or releases too easily**
- Tune `PINCH_START_DISTANCE` and `PINCH_RELEASE_DISTANCE` together.
- Keep release distance greater than start distance to preserve hysteresis.

**Air Tap triggers accidentally or does not trigger**
- Tune push/release thresholds in small increments.
- Depth (`z`) estimates are device- and camera-dependent. Test in consistent lighting and distance.

**Overlay is slow**
- Lower `CAMERA_WIDTH` / `CAMERA_HEIGHT` (for example, 640×480).
- Close other camera-heavy applications.
- Performance depends on CPU, camera driver, and MediaPipe runtime.

## Safety and limitations

- PyAutoGUI sends real mouse and keyboard actions to the active Windows desktop. Test in a harmless app first.
- This build sets `pyautogui.FAILSAFE = False`; keep a physical mouse/keyboard available and close AirOS using the EXIT control.
- Do not use this prototype to operate machinery, vehicles, medical equipment, financial transactions, or other safety-critical systems.
- The current script tracks one hand and relies on camera-derived landmarks. It does not guarantee accurate recognition in all environments.
- Voice control and eye tracking are not implemented in this script. They may be evaluated separately where compatible hardware and software are available.
- Android/iPadOS support is outside the scope of this Windows desktop build.

## Project files

```text
.
├── airos_main_tablet_test.py
├── README.md
├── AIR_OS_Introduction.pdf
└── requirements.txt
```

## License

No open-source license has been specified for this project. Unless the repository owner adds a license file, all rights remain with the copyright holder and reuse or redistribution is not automatically granted.

## Credits

**AIR Touch / AirOS**  
Founder: **Neetesh Shivhare**
