# State of Decay-like (Python + Kivy)

2D top-down survival game prototype. Current stage: procedural world generation and a touch map viewer.

## Run
    pip install kivy numpy
    python main.py

Touch: one finger = pan, two fingers = pinch zoom (mouse wheel on desktop).
Buttons: change seed. Generation runs in a background thread with a progress bar.

## World generation (worldgen.py, tuned in config.py)
Map 2x2 km: coarse grid 500x500 (4 m cells) for planning, objects stored in metres.
Layers: biomes (swamp/field/forest + water overlay, domain-warped noise) -> bases
(towns and villages, weighted sampling) -> main roads (A* on a cost map, MST + loops)
-> town/village streets -> buildings (quotas, weight curves vs base/road distance,
battleship-style spacing) -> dirt roads to remote buildings -> trees and rocks.

## Roadmap
Fine grid (0.5 m) chunks with walls/doors/interiors, player + touch joystick, zombies,
looting, survivors, base management.
