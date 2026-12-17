# LS-Demo

A virtual light microscope simulator for life-science demos. Pure Python stdlib
(`tkinter`) — no dependencies to install.

## Run

```sh
python main.py
```

## Features

- **6 procedural specimen slides** — blood smear, Elodea leaf, onion
  epidermis, pond water (protozoa/algae), Gram-stained bacteria, and H&E
  histology. Each renders thousands of cells/organisms procedurally.
- **Objective turret** — 4x / 10x / 40x / 100x (oil) with real field-of-view
  and scale-bar changes.
- **Focus controls** — coarse and fine focus knobs; specimens have depth, so
  only the focal plane is sharp (defocus is simulated with dithering).
- **Illumination** — light intensity knob and lamp toggle.
- **Motorized stage** — X/Y knobs, CENTER button, and a clickable slide map
  minimap showing the viewport position.
- **Auto Scan** — raster-scans the whole slide automatically.
- **Capture** — snapshot any view; open captures in a zoomable/pannable
  viewer window.

## Files

- `main.py` — entry point
- `microscope.py` — the simulator (specimen generators + tkinter UI)
