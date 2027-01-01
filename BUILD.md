# Building Forma

The two 3MF files in the repository are the v1.0 release. All generated files go under `build/`, so you can compare a new build with the originals. The geometry build needs only the tracked source and Python packages. You can run it without a printer, a GitHub account or an existing 3MF.

## Get the files

Use Git LFS to download the two release projects if you plan to check them against the source. The [release page](https://github.com/TJurijs/chess/releases/tag/v1.0) also has complete downloads.

```sh
git lfs install
git clone https://github.com/TJurijs/chess.git
cd chess
git lfs pull
```

Run all commands from the repository root. The release was built on Windows using 64-bit Python 3.12 and Bambu Studio 02.09.02.65. Keep Python assertions enabled for all builds and tests.

## Rebuild the editable project

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.package
```

This creates `build/START HERE - Chess.3mf`. To compare the file with the release on Windows, run `Get-FileHash -LiteralPath 'START HERE - Chess.3mf','build/START HERE - Chess.3mf'`. Library or platform differences can change triangle ordering or ZIP compression.

| Location | What to edit |
| --- | --- |
| [Board and samples](src/board/geometry.py) | Squares, frame, magnet and washer pockets, tabs, sockets and grip reinforcement |
| [Chess pieces](src/pieces/README.md) | Turned profiles, knight, nut seats, sample bases and support blockers |
| [Part map](src/project/parts.json) | Named geometry fragments and stable Studio part identifiers |
| [Studio template](src/project/template/) | Plate layout, materials, tower locations, modifiers, layer heights and pause instructions |
| [Packager](src/package.py) | Assembly of the geometry and template into an editable Bambu Studio project |

The generator creates fresh geometry for each unique part, then assigns it to the saved plate layouts. The plate coordinates, variable layer profiles and pause positions are calibrated together. If you change a height, check all three in Preview. Scaling the project also scales the hardware cavities.

## Rebuild the pre-sliced project

```powershell
.\.venv\Scripts\python.exe -m src.slice
.\.venv\Scripts\python.exe tests/verify.py build
```

The default Studio path is `C:\Program Files\Bambu Studio\bambu-studio.exe`. To use a different installation, pass `--studio "path/to/executable"` to `src.slice`. This runs the slicer locally. It never sends a print job.

Bambu Studio uses a project-wide prime tower width. The first export keeps the 55 mm tower preset for the board. A second export re-slices only plate 11 with a 28 mm tower, 100% infill gap, 0.42 mm line width and rib wall off. The packager combines the native plate files, previews and metadata, then checks each G-code file against its Studio export. The result is `build/PRINT - Chess - P1S 0.4 - SuperTack.gcode.3mf`. Studio logs stay under `build/`.

Predicted times, metadata and toolpaths can vary between slices. Inspect the result on your machine, particularly the board tower clearance and the supports under each knight's chin. Keep the saved PLA to PETG purge settings.

## Check the release

```powershell
.\.venv\Scripts\python.exe tests/verify.py --quick
.\.venv\Scripts\python.exe tests/verify.py
```

The quick run needs only standard Python. It reads both 3MF archives and checks plate assignments, file checksums, hardware pauses, cooling, tower settings and material changeovers. The full run also checks the actual extrusion paths for board joints, hardware fit, checker alignment, tower clearance, nut covers and support contacts. Use `-v` for individual measurements.

`tests/chin_reference.npz` contains two binary masks from the physical test design chosen for the knight. They provide a coverage reference for the sliced chin. Digital checks cannot establish the tolerances of another printer or batch of metal inserts. Run plates 01 and 02 before making the set.

## Rebuild the guide

```powershell
.\.venv\Scripts\python.exe src/guide/make_guide.py
```

The guide generator uses Segoe UI, Georgia and Consolas from the Windows Fonts directory. It writes `build/Chess - Print guide.pdf` and checks the six pages. [The plate summary](src/guide/summary.json) holds the published slice estimates. [The diagram data](src/guide/strips.json) describes the knight and support silhouette. Update these inputs and check the hardware instructions if you change the design.
