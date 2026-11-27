"""Download free CC0 assets from Poly Haven (polyhaven.com) into $CHIBI_ASSETS (default <project>/assets).
Re-run safe: files that already exist are skipped.

  python fetch.py preset room|character|hill_station|street|forest     everything a ready-made set needs
  python fetch.py model fir_tree_01 boulder_01 ...                       glTF models (or .blend when no glTF)
  python fetch.py texture aerial_grass_rock ...                          PBR texture sets (diff/rough/normal/ao)
  python fetch.py hdri alps_field [--res 4k]                             sky + lighting
  python fetch.py search hdris mountain                                  find ids by name/tag (hdris|models|textures)
  python fetch.py size model fir_tree_01                                 download size first (some trees are ~1 GB)
"""
import json, os, sys, urllib.request
from paths import ASSETS

UA = {"User-Agent": "chibi-realism-fetch/1.0"}
PRESETS = {
    "character": {"texture": ["cotton_jersey", "denim_fabric_05"]},
    "room": {"model": ["wooden_table_02", "modern_arm_chair_01", "desk_lamp_arm_01", "potted_plant_02", "decorative_book_set_01",
                       "office_notepads", "stationery_supplies", "standing_picture_frame_01", "wall_clock", "wooden_bookshelf_worn"],
             "texture": ["painted_plaster_wall", "wood_floor"], "hdri": ["art_studio"]},
    "hill_station": {"model": ["fir_sapling", "pine_sapling_small", "shrub_02", "boulder_01", "grass_medium_01", "painted_wooden_bench"],
                     "texture": ["aerial_grass_rock", "cliff_side", "cobblestone_floor_01", "blue_plaster_weathered", "clay_plaster",
                                 "corrugated_iron", "brown_planks_05"], "hdri": ["alps_field"]},
    "street": {"model": ["fire_hydrant", "modular_street_seating", "street_lamp_01", "Barrel_01", "potted_plant_02"],
               "texture": ["asphalt_02", "concrete_pavement", "brick_wall_02", "concrete_wall_003", "clay_roof_tiles", "clay_plaster"],
               "hdri": ["german_town_street"]},
    "forest": {"model": ["fir_sapling", "pine_sapling_small", "island_tree_02", "shrub_01", "boulder_01", "fern_02", "dead_tree_trunk"],
               "texture": ["forest_ground_04", "cliff_side"], "hdri": ["forest_slope"]},
}


def get(url, dst):
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r, open(dst + ".part", "wb") as f:
        f.write(r.read())
    os.replace(dst + ".part", dst)


def files(aid):
    with urllib.request.urlopen(urllib.request.Request(f"https://api.polyhaven.com/files/{aid}", headers=UA), timeout=60) as r:
        return json.load(r)


def model(aid, res="2k"):
    f = files(aid)
    g = f["gltf"][res]["gltf"] if "gltf" in f else f["blend"][res]["blend"]      # some sets only ship .blend
    d = os.path.join(ASSETS, aid)
    get(g["url"], os.path.join(d, os.path.basename(g["url"])))
    for rel, inc in g.get("include", {}).items():
        get(inc["url"], os.path.join(d, rel))


def texture(aid, res="2k"):
    f = files(aid)
    for m in ("Diffuse", "nor_gl", "Rough", "AO", "Displacement"):
        if m in f:
            u = f[m][res]["jpg"]["url"] if "jpg" in f[m][res] else f[m][res]["png"]["url"]
            get(u, os.path.join(ASSETS, aid, os.path.basename(u)))


def hdri(aid, res="2k"):
    u = files(aid)["hdri"][res]["hdr"]["url"]
    get(u, os.path.join(ASSETS, os.path.basename(u)))


def search(kind, word):
    with urllib.request.urlopen(urllib.request.Request(f"https://api.polyhaven.com/assets?type={kind}", headers=UA), timeout=60) as r:
        data = json.load(r)
    w = word.lower()
    for k, v in data.items():
        tags = " ".join(v.get("tags", []) + v.get("categories", []))
        if w in k.lower() or w in tags.lower():
            print(f"{k:34s} {tags[:90]}")


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    res = "2k"
    if "--res" in argv:
        i = argv.index("--res"); res = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    cmd, ids = argv[0], argv[1:]
    if cmd == "search":
        return search(ids[0], ids[1])
    if cmd == "size":
        for aid in ids[1:]:
            f = files(aid); k = "gltf" if "gltf" in f else "blend"; g = f.get(k, {}).get(res, {}).get(k, {})
            print(f"{aid:28s} {(g.get('size', 0) + sum(v.get('size', 0) for v in g.get('include', {}).values())) / 1e6:8.1f} MB")
        return
    if cmd == "preset":
        for name in ids:
            for kind, lst in PRESETS[name].items():
                main([kind, *lst, "--res", res])
        return
    fn = {"model": model, "texture": texture, "hdri": hdri}[cmd]
    for aid in ids:
        fn(aid, res); print(cmd, aid, "ok", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
