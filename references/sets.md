# Sets: real worlds around the character

The rule: everything except the character comes from real-world sources (HDRI photos for sky and distance,
photo-scanned models, PBR textures), lit by real lights.  Procedural geometry is fine for simple shapes (walls,
roads, boxes) **only** when it wears a real texture.

## Building blocks (`kit.py`)

```python
import kit
kit.hdri_world("alps_field", strength=1.0, rot_z=0)   # sky + light; rot_z turns it (put mountains/city behind the action)
kit.sun(energy=3.5, elevation=35, azimuth=-40)          # crisp shadows; match the HDRI's sun
root, objs = kit.asset("fir_tree_01", loc=(x, y, z), rot_z=deg, scale=1.0, keep=None)   # any downloaded model
m = kit.tex_mat("walls", "clay_plaster", tint=(1, .9, .8), scale=0.5, box=True)        # PBR material; box=True needs no UVs
kit.plane(...), kit.flat(name, rgb, rough), kit.emit_mat(name, rgb, strength), kit.light(kind, name, loc, W, rgb, target=...)
```

Find assets: `python fetch.py search hdris sunset`, `search models bench`, `search textures roof`.  Download with
`fetch.py hdri|model|texture <id>` (2k default, `--res 4k` for hero close-ups).

## Indoor: `room.build(scene, screen_dir=None, laptop_screen=True)`

Night desk room: wooden desk, armchair, desk lamp, books, corkboard with sticky notes, fairy lights, bookshelves,
plant, wall clock, a front wall with a night-city window, a modern laptop whose screen plays `screen/s_####.png`.
The character sits at `(0, room.SEAT_Y, 0.2)` facing the camera; desk top at `room.DESK_Z`.  Lighting: warm lamp key,
light-theme screen glow on the face, blue rim from behind, soft front fill, HDRI at 0.035 for reflections only.

## Outdoor (`outdoor.py`)

Ready-made sets (download the matching preset first):

| set | call | stand the character at |
|---|---|---|
| Hill station / mountains | `outdoor.hill_station(sc, hdri="alps_field", hdri_rot=0, evening=False)` | flat terrace around (0, 0); wooden railing on the valley side at y ≈ 5 |
| Town street | `outdoor.street(sc, hdri="german_town_street", evening=False)` | pavement (5.5, y, 0.15) or road (0, y, 0) |
| Forest clearing | `outdoor.forest(sc, hdri="forest_slope")` | clearing around (0, 0) |

`evening=True` lowers the sun, warms the light and lights the windows.  Other HDRIs worth knowing:
`fouriesburg_mountain_lookout`, `drakensberg_solitary_mountain`, `autumn_hill_view`, `cobblestone_street_night`,
`autumn_forest_01`, `belfast_sunset`.

Compose your own from the pieces:

```python
outdoor.terrain(size=400, amp=16, flat_r=7, rise=35, seed=3, grass="aerial_grass_rock", rock="cliff_side")
z = outdoor.ground_height(x, y)                 # put anything on the ground
outdoor.scatter("pine_tree_01", 40, (x0, x1, y0, y1), avoid=((0, 0, 9),), min_gap=4)   # real models, shared meshes
outdoor.house((x, y), w=6, d=5, floors=2, wall="clay_plaster", wall_tint=(1,.9,.8), roof="corrugated_iron",
              roof_tint=(.75,.2,.15), roof_kind="gable"|"flat", lit=False, name="cottage1")
outdoor.railing([(x, y), ...]); outdoor.path([(x, y), ...], width=2.2, tex="cobblestone_floor_01")
outdoor.mist(density=0.0025, height=25)          # valley haze; never use a world volume (it blacks out the sky)
```

How the realism comes together outdoors:
- **Distance is the photo.**  The HDRI supplies the far mountains / skyline at full photo quality; 3D only needs
  to cover the foreground and middle ground.  Rotate it (`hdri_rot`) until the best part sits behind the action.
- **Middle ground is real models**: scattered trees and rocks at varied scale and rotation, never in rows.
- **Ground blends**: grass on gentle slopes, rock on steep ones (done in `terrain()`); add a path where people walk.
- **Haze** separates layers: a thin mist volume makes depth read instantly.
- **Sun + HDRI agree**: same direction and colour, or the shadows look pasted on.
- **Exposure**: daylight HDRIs are bright - start at `view_settings.exposure = -0.3` and check a still.

Buildings beyond cottages/terraced streets: combine `house()` blocks (vary floors, tints, roof kinds), add balconies
or signs as textured boxes, and dress with real models (`street_lamp_01`, `fire_hydrant`, benches, barrels, plants).

## Performance on a laptop

- **Check model sizes before downloading**: `python fetch.py size model fir_tree_01` -> 487 MB, `pine_tree_01` ~1 GB.
  Full Poly Haven trees crash integrated GPUs.  Use saplings sized up with `scatter(..., height=(7, 13))`
  (`fir_sapling` 25 MB, `pine_sapling_small` 22 MB, `island_tree_02` 46 MB). At mid-distance they read as full trees,
  and the HDRI photo carries the far forest.

- Scatter shares mesh data between copies - hundreds of trees are fine.  Big HDRIs (8k) and 4k textures are not.
- Integrated GPUs (~512 MB) crash on huge scenes: keep terrain `res` ≤ 200 and texture res at 2k.
