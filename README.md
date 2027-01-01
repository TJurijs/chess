# Forma chess

A weighted chess set for the **Bambu Lab P1S** with a 0.4 mm nozzle, AMS and Cool Plate SuperTack. Four panels slide together to make a 460 × 460 mm board. Each piece holds a steel nut inside its base. The knight prints in one piece.

[Download the print kit](https://github.com/TJurijs/chess/releases/download/v1.0/Forma-Chess-v1.0.zip) · [Read the six-page guide](Chess%20-%20Print%20guide.pdf) · [All release files](https://github.com/TJurijs/chess/releases/tag/v1.0)

![Design render of the 32 light and dark pieces on the assembled board](src/guide/Set.png)

**55 mm squares** · **95 mm king** · **8.8 mm board thickness** · **32 pieces**

## Choose a file

| Download | When to use it |
| --- | --- |
| [Print kit ZIP](https://github.com/TJurijs/chess/releases/download/v1.0/Forma-Chess-v1.0.zip) | Includes both projects and the illustrated guide. Unzip it first. |
| [PRINT · Pre-sliced 3MF](https://github.com/TJurijs/chess/releases/download/v1.0/Forma-Chess-P1S-0.4-SuperTack.gcode.3mf) | For the exact P1S setup above. Open in Bambu Studio Preview, check the selected plate and AMS mapping, then print one plate at a time. |
| [START HERE · Editable 3MF](https://github.com/TJurijs/chess/releases/download/v1.0/Forma-Chess-Editable.3mf) | For inspecting or changing the design. Recheck pauses, supports and tower clearance after slicing. Page 5 of the guide explains the smaller tower for plate 11. |
| [Print and assembly guide](https://github.com/TJurijs/chess/releases/download/v1.0/Forma-Chess-Guide.pdf) | Hardware dimensions, magnet orientation, board layout and a one-page pause checklist. |

Use the release downloads for printing. They contain the complete files and work without Git LFS.

## Print the two small tests first

1. **Plate 01** tests the joint at full thickness. It takes two washers and two magnets. Mark the same pole on every magnet before inserting them. The two test halves print in opposite orientations, so one mark faces up and the other faces down. Follow the diagram on page 3.
2. **Plate 02** tests three weighted bases. Seat one M10, one M12 and one M16 nut at the same pause. Check that the lids close cleanly and the inserts stay snug.
3. **Plates 03–06** make the board. Leave the orientations as saved. Two panels print checks up and two print checks down.
4. **Plates 07–09 and 10–12** make the light and dark armies. Only the knights on 08 and 11 use tree supports. A thin PETG contact layer separates the PLA tree from the chin.

> [!IMPORTANT]
> Every plate has one programmed pause. The custom pause moves the bed down 80 mm for access and returns it on resume. Wait for motion to stop. Keep clear of the hot nozzle. If an insert sticks above the rim, keep the print paused until it sits below the rim. Clear your hands and tools before resuming.

## Hardware

Measure a sample before buying the full quantity. Nut width is measured across opposite flats. Test hardware stays sealed in the test prints.

| Insert | Target dimensions in mm | Set | Tests | Buy with tests |
| --- | --- | ---: | ---: | ---: |
| M10 hex nut | 16.8 across flats × 7.7 high | 16 | 1 | 17 |
| M12 hex nut | 18.8 across flats × 9.5 high | 12 | 1 | 13 |
| M16 hex nut | 23.7 across flats × 12.4 high | 4 | 1 | 5 |
| Large M10 steel washer | 29.8 outer × 10.5 inner × 2.3 thick | 32 | 2 | 34 |
| Axially magnetized disc | 8 diameter × 2.6 thick | 16 | 2 | 18 |

> [!WARNING]
> Keep loose magnets away from children. Stop using a panel if it cracks and exposes a magnet. Suspected magnet ingestion requires immediate medical attention. [CPSC magnet safety](https://www.cpsc.gov/Safety-Education/Safety-Education-Centers/Magnets)

## AMS and filament budget

Use **Mapping** in Bambu Studio. Check the material in each slot before sending a job, especially if the dark PLA and PETG look alike.

| Slot | Role | Material | Set only | Both tests |
| --- | --- | --- | ---: | ---: |
| 1 | Draft | Bambu PLA Matte | — | 46.7 g |
| 2 | Light | Bambu PLA Matte | 857.5 g | — |
| 3 | Dark | Bambu PLA Matte | 252.2 g | 3.1 g |
| 4 | Support interface | Bambu PETG Basic | 11.6 g | — |

The slicer estimates **47 h 17 min** for plates 03–12, plus **2 h 22 min** for the test plates. Allow extra material and time for pauses, setup and retries. The dark pieces use 3% gyroid infill. Their nut pockets and exterior dimensions match the light pieces.

## Design and verification

The hardware fits, joint and knight chin were developed with physical samples. The complete v1.0 files have been checked digitally. A full production run of every plate has yet to be confirmed. The image above is a render.

For the geometry, slicer settings, rebuild commands and verification suite, see [Building Forma](BUILD.md). To report a problem, include the plate number, Bambu Studio version, printer setup and measured insert sizes. Remove account and printer identifiers from screenshots.

The piece proportions draw on the [World Chess set](https://shop.sahafederacija.lv/en/products/official-world-chess-pieces-fide-approved). Forma is an independent project with no official endorsement or tournament certification.
