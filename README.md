# Gesture Volume Control with Hand Gestures

A Windows desktop project that uses a webcam to detect hand landmarks and adjust
system audio volume from the distance between the thumb tip and index-finger tip.

## Features

- Live webcam stream in a Flask web dashboard
- MediaPipe hand-landmark detection (21 landmarks)
- Finger-gap-to-volume mapping (0–100%)
- Smoothed volume updates to reduce jitter
- Automatic and manual calibration
- Open-hand / closed-hand gesture state for unlock and lock
- Dashboard metrics: volume, finger distance, FPS and response time

## Technology

- Python 3.10 or 3.11 (recommended)
- Flask
- OpenCV
- MediaPipe
- NumPy
- Pycaw and comtypes (Windows audio control)
- HTML, CSS and JavaScript

> **Platform note:** Pycaw uses the Windows audio endpoint API. This project is
> intended for Windows 10/11. The volume-control portion will not run natively
> on macOS or Linux without replacing the audio-control implementation.

## Requirements

- Windows 10 or Windows 11, 64-bit
- Python 3.10 or 3.11
- VS Code (recommended)
- Built-in or USB webcam
- Internet connection for the first-time Python package installation and the
  dashboard's Chart.js CDN

## Run in Visual Studio Code

### 1. Extract and open the project

1. Download and extract `Gesture-Volume-Control.zip`.
2. Open VS Code.
3. Select **File → Open Folder**.
4. Choose the extracted `Gesture-Volume-Control` folder.

### 2. Check Python

Open **Terminal → New Terminal** in VS Code and run:

```powershell
py --version
```

If Python is not installed, install Python 3.10 or 3.11 and enable the
**Add Python to PATH** option during installation.

### 3. Create a virtual environment

```powershell
py -3.11 -m venv .venv
```

If you installed Python 3.10 instead, use `py -3.10`.

### 4. Activate the environment

```powershell
.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use Command Prompt in VS Code and run:

```bat
.venv\Scripts\activate.bat
```

### 5. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 6. Run the application

```powershell
python app.py
```

When the terminal displays the local address, open this in Chrome or Edge:

**http://127.0.0.1:5000**

Keep the terminal running while using the dashboard. To stop the server, return
to the terminal and press **Ctrl+C**.

## How to use

1. Allow camera access if Windows or your browser requests it.
2. Place your hand in view of the webcam.
3. Move your thumb and index finger closer together or farther apart.
4. The dashboard displays the detected gesture, finger gap and current volume.
5. Choose Auto Calibration or Manual Calibration in the dashboard.
6. A closed-hand gesture locks volume updates; an open-hand gesture unlocks
   them. Keep your hand visible and well lit for more reliable tracking.

## Project structure

```text
Gesture-Volume-Control/
├── app.py                  # Flask server, camera, hand tracking and audio control
├── requirements.txt        # Python dependencies
├── README.md               # Setup and usage guide
├── .gitignore              # Files excluded from version control
├── run_windows.bat         # Optional Windows launcher
├── templates/
│   └── index.html          # Dashboard page
└── static/
    ├── script.js           # Dashboard updates and chart
    └── style.css           # Dashboard styling
```

## Troubleshooting

### `py` or `python` is not recognized

Reinstall Python and enable **Add Python to PATH**, then restart VS Code.

### `ModuleNotFoundError`

Make sure the virtual environment is activated (the terminal usually shows
`(.venv)`) and run:

```powershell
python -m pip install -r requirements.txt
```

### MediaPipe installation fails

Use 64-bit Python 3.10 or 3.11. Check the selected interpreter in VS Code:
**Ctrl+Shift+P → Python: Select Interpreter → .venv**.

### Webcam does not open

- Close Camera, Teams, Zoom or other applications using the webcam.
- Check **Windows Settings → Privacy & security → Camera**.
- Confirm that Windows allows desktop apps to access the camera.
- Try another USB port if using an external webcam.

### Volume does not change

- Confirm that Windows has an active playback device.
- Run the terminal and VS Code normally (not in a restricted environment).
- Check that the hand is detected and that the dashboard is not showing Locked.
- This implementation uses Pycaw and therefore requires Windows.

### Dashboard chart does not appear

The chart library is loaded from a CDN, so check your internet connection. The
core webcam and volume logic does not depend on the chart.

## Notes and limitations

- The application processes webcam frames locally; it does not upload the
  webcam stream to a remote server.
- Good lighting and a clear view of the hand improve detection.
- Finger-distance mapping is a simple rule-based approach, not a trained
  classification model.
- The project binds the Flask development server to `127.0.0.1` so it is
  available only on the local computer by default.
- Close the application with Ctrl+C when finished.

## Academic project summary

The workflow is:

`Webcam → OpenCV frame processing → MediaPipe hand landmarks → Thumb/index distance → Calibration and smoothing → Pycaw system volume → Flask dashboard`

This follows the project description in the supplied report and presentation.
