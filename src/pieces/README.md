# Piece geometry

`generate(output_dir)` builds the part meshes for plates 02 and 07–12.
Both colors use the same geometry. Lengths are in millimeters, with Z zero
on the build surface.

| Nut | Pieces | Measured flats | Floor Z | Rim Z | Test base |
|---|---|---:|---:|---:|---|
| M10 | Pawn | 16.80 | 3.56 | 11.60 | Pawn |
| M12 | Rook, bishop, knight | 18.80 | 1.76 | 11.60 | Rook |
| M16 | King, queen | 23.70 | 1.88 | 14.60 | King |

The rim marks the last open layer. The slicer pauses before printing
that layer. Plate 02 extends the straight section of the smaller two
feet by 3 mm to bring all three rims to Z 14.60. Each test has a 0.96 mm lid.

* `turn.py` defines the revolved profiles, including the knight's base.
* `horse.py` builds the carved head and neck from a sampled implicit surface.
* `seats.py` defines the finished nut pockets. The hex cavity is 0.50 mm
  wider across the flats than the measured nut. Three ribs project
  0.18 mm past the nut's flat faces. The central post shortens the bridge.
* `models.py` combines the surfaces and writes the XML fragments.
  The temporary bore in `exterior()` reproduces the original triangulation
  and is discarded. Adjust the hardware fit in `seats.py`.

The zone meshes tell the slicer where to reinforce the grips. The knight's
`keep-open` mesh excludes supports inside the pocket and around carved
details. If you change the rim or the height of a figure, review the
project's layer profiles and pause positions before printing.
