# Building Forma

The editable 3MF in the repository contains all 12 plates. All generated files go under `build/`, so you can compare a new build with the original files. The geometry build needs only the tracked source and Python packages. You can run it without a printer, a GitHub account or an existing 3MF.

## Get the files

Use Git LFS to download the release project if you plan to check it against the source. The [release page](https://github.com/TJurijs/chess/releases/tag/v1.0) also has complete downloads.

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

## Check the release

```powershell
.\.venv\Scripts\python.exe tests/verify.py --quick
.\.venv\Scripts\python.exe tests/verify.py
```

The quick run uses standard Python to check the editable project, including profiles, assignments and insertion pauses. The full run opens a temporary slice with Bambu Studio and verifies its layer stops, tower clearances, changeovers, hardware seats, board seams and knight supports. The slicer runs locally and never sends a print job. The temporary export is discarded when the checks finish.

To test a rebuild, run `.\.venv\Scripts\python.exe tests/verify.py build`. Use `-v` for detailed measurements and `--studio "path/to/executable"` to specify another Bambu Studio installation. The standard P1S pause and 55 mm tower preset apply throughout the project.

`tests/chin_reference.npz` contains two binary masks from the physical test design chosen for the knight. They provide a coverage reference for the sliced chin. Digital checks cannot establish the tolerances of another printer or batch of metal inserts. Run plates 01 and 02 before making the set.

## Rebuild the guide

```powershell
.\.venv\Scripts\python.exe src/guide/make_guide.py
```

The guide generator uses Segoe UI, Georgia and Consolas from the Windows Fonts directory. It writes `build/Chess - Print guide.pdf` and checks the four pages. [The plate summary](src/guide/summary.json) holds the published slice estimates. [The diagram data](src/guide/strips.json) describes the knight and support silhouette. Update these inputs and check the hardware instructions if you change the design.
