# Forma chess

A weighted chess set for the **Bambu Lab P1S** with a 0.4 mm nozzle, AMS and Cool Plate SuperTack. Four panels slide together to make a 460 × 460 mm board. Each piece holds a steel nut inside its base. The knight prints in one piece.

[Download the print kit](https://github.com/TJurijs/chess/releases/download/v1.0/Forma-Chess-v1.0.zip) · [Read the four-page guide](Chess%20-%20Print%20guide.pdf) · [All release files](https://github.com/TJurijs/chess/releases/tag/v1.0)

![Design render of the 32 light and dark pieces on the assembled board](src/guide/Set.png)

**55 mm squares** · **95 mm king** · **8.8 mm board thickness** · **32 pieces**

Inspired by the [official FIDE World Championship chess set](https://shop.worldchess.com/pages/championship-chess-set). Forma is an independent design.

## Start with the two fit tests

Unzip the kit and open [START HERE - Chess.3mf](https://github.com/TJurijs/chess/releases/download/v1.0/Forma-Chess-Editable.3mf) in Bambu Studio. This one editable project holds all 12 plates. Keep the saved orientations, layer heights and 100% scale. Slice one plate at a time. Check the tower clearance and the pause in Preview before sending.

| Plates | Print | Pause before layer | What to insert per plate |
| --- | --- | ---: | --- |
| 01 | Joint test in Draft + any PLA | 21 | 2 washers and 2 magnets. Left dot up, right dot down. |
| 02 | Base test in Draft PLA | 121 | 1 M10, 1 M12 and 1 M16 nut |
| 03, 06 | Board tabs, checks up | 21 | 8 washers and 4 magnets, all dots down |
| 04, 05 | Board sockets, checks down | 21 | 8 washers and 4 magnets, all dots up |
| 07, 10 | Pawns, rooks and bishops | 96 | 8 M10 nuts in front, 4 M12 nuts at the back |
| 08, 11 | Knights | 96 | 2 M12 nuts |
| 09, 12 | King and queen | 121 | 2 M16 nuts |

Mark the same pole on every magnet. Page 2 of the [illustrated guide](https://github.com/TJurijs/chess/releases/download/v1.0/Forma-Chess-Guide.pdf) shows the marking method. Follow the assembly diagram on page 3 after all four panels have cooled.

> [!IMPORTANT]
> Each plate uses one standard P1S pause. Wait for motion to stop and keep clear of the hot nozzle. Depending on tolerances, nuts, washers and magnets can take a little pressure to seat. Each insert must sit snug and flush against the pocket floor, below the rim. Stay paused if it rocks or sticks up. Clear your hands and tools before resuming.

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

Use **Mapping** in Bambu Studio. Plate 01 uses Draft plus about 3.1 g of any second PLA color, assigned to slot 3 by default. Check the mappings again before printing the board.

| Slot | Role | Material | Estimate |
| --- | --- | --- | ---: |
| 1 | Draft | Bambu PLA Matte | 46.7 g for the two tests |
| 2 | Light | Bambu PLA Matte | 857.5 g for the set |
| 3 | Dark | Bambu PLA Matte | 259.7 g for the set |
| 4 | Optional knight interface | Bambu PETG Basic, any color | 11.8 g for the set |

The slicer estimates **47 h 39 min** for plates 03 to 12 with PETG. Allow extra time and material for the tests, pauses and retries. The dark pieces use 3% gyroid infill.

### Knights with or without PETG

Keep tree supports on plates 08 and 11. The saved settings use a thin PETG layer under the chin for easier removal. Blue identifies this material in Preview. Any PETG color works.

For **PLA only**, select both knight groups in Objects and change these Support settings on each plate. Set **Support/raft interface** to **Default**, **Top Z distance** to **0.20 mm** and **Top interface spacing** to **0.50 mm**. Re-slice and confirm that only the piece PLA is used. Expect a slightly rougher surface under the chin.

## Verification

The hardware fits, joint and knight chin were developed with physical samples. All 12 plates passed digital checks in Bambu Studio. A complete production run of every plate remains unconfirmed. The image above is a render.

For the geometry, slicer settings and test suite, see [Building Forma](BUILD.md). To report a problem, include the plate number, Bambu Studio version, printer setup and measured insert sizes. Remove account and printer identifiers from screenshots.
