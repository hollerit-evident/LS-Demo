# LS-Demo

A virtual light microscope simulator for life-science demos, built with
Python + PySide6 (dark, dockable-panel UI).

## Run

```sh
pip install PySide6 customtkinter pillow
python main.py
```

(`customtkinter` is only needed because `microscope_qt.py` reuses helpers
from the legacy `microscope.py` module.)

## Features

- **Image of the Year scan slides** — real award-winning microscopy images
  from `image-of-the-year/` load as slides; objectives act as digital zoom,
  stage knobs pan, focus applies defocus blur, light dims the scan.
- **Two UI depths** — a SIMPLE mode (slide list, map, objectives, big
  Start Scan / Capture Image / Open Captures buttons, animated mock scan)
  and a PRO mode with imaging modes (BF/DIC/POL/PC + FITC/DAPI/TRITC
  fluorescence pseudo-coloring), an advanced mock-feature grid, sliders,
  camera controls, histogram, export and presets.
- **Live state readout** — objective, imaging mode, light and stage
  position always visible in the header.

## Files

- `main.py` — entry point (PySide6 app)
- `microscope_qt.py` — the PySide6 simulator (dockable panels, scroll areas)
- `microscope.py` — legacy tkinter version; shared constants/helpers only
- `image-of-the-year/` — scan slide images
- `evident-logo-kit-2025-v1/` — branding assets
