"""Validate the generated artefacts and alignment without opening Blender."""

import json
import struct
import xml.etree.ElementTree as ET

from generate_world import parse_args
from validate_pedestrians import validate_crowd
from world_data import BAR, MAD, MAN, RURAL, Territory, distance_segment, inside


def glb(path):
    data = path.read_bytes()
    magic, version, length, json_length, kind = struct.unpack_from("<4sIII4s", data)
    assert (magic, version, length, kind) == (b"glTF", 2, len(data), b"JSON"), path
    doc = json.loads(data[20:20 + json_length])
    assert all("uri" not in buffer for buffer in doc["buffers"]), path
    assert "EXT_meshopt_compression" in doc["extensionsUsed"], path
    assert "cameras" not in doc, path
    return doc


def batches(doc):
    return {node["name"]: node for node in doc["nodes"] if "layer" in node.get("extras", {})}


def main():
    args = parse_args()
    world = Territory(args)
    world.build()
    root = args.output

    def data(name):
        return json.loads((root / "data" / f"{name}.json").read_text(encoding="utf-8"))

    network = data("road_network")
    assert data("world_metadata")["validation"] == world.validation
    assert network == json.loads(json.dumps({"nodes": list(world.nodes.values()), "edges": world.roads}))
    for name in ("regions", "blocks", "buildings", "parks"):
        assert data(name) == json.loads(json.dumps(getattr(world, name))), name
    geography = data("points_of_interest")
    assert geography == json.loads(json.dumps(world.pois))
    from geography import enclosed
    areas = {p["id"]: p for p in geography}
    lake = areas["GEO-LAGO"]["polygon"]
    assert all(all(enclosed(p, lake) for p in boat["polygon"]) for boat in geography if boat["kind"] == "boat")
    assert all(enclosed(areas[k]["geometry"][-1], lake) for k in ("GEO-RIO", "GEO-MUELLE-1", "GEO-MUELLE-2"))
    for pier in (item for item in geography if item["kind"]=="pier"):
        assert all(enclosed(end,lake) for finger in pier["fingers"] for end in finger), pier["id"]
    river = areas["GEO-RIO"]["geometry"]
    assert all(a[2] >= b[2] for a, b in zip(river, river[1:])), "El río debe descender hacia el lago"
    edge_ids = {r["id"] for r in network["edges"]}
    assert all(set(p.get("roadIds", ())) <= edge_ids for p in geography)
    edges = {e["id"]: e for e in network["edges"]}
    blocks = {b["id"]: b for b in world.blocks}
    for site in (p for p in geography if "blockId" in p):
        parcel = blocks[site["blockId"]]
        assert parcel["region"] == site["region"]
        assert all(inside(p, parcel["polygon"], tolerance=.3) for p in site["polygon"]), site["id"]
        assert not any(b["blockId"] == site["blockId"] for b in world.buildings + world.parks), site["id"]
        for path, road in zip(site["paths"],site["roadIds"],strict=True):
            r=edges[road]
            curb=min(distance_segment(path[-1],a,b) for a,b in zip(r["geometry"],r["geometry"][1:]))
            assert curb <= r["width"]/2+1, (site["id"],road,curb)
        if site["kind"]=="stadium":
            assert len(set(site["roadIds"]))>=3, site["id"]
    island=areas["GEO-ISLA-SOL"]
    assert all(enclosed(p,lake) for p in island["polygon"])
    assert enclosed(edges["GEO-V-PLAZA-ISLA"]["geometry"][-1],island["polygon"])
    assert not enclosed(edges["GEO-V-PUENTE-ISLA"]["geometry"][0],lake)
    chain=[edges[i] for i in ("INT-MM-S02","GEO-V-DESVIO-ISLA","GEO-V-ISLA","GEO-V-PUENTE-ISLA","GEO-V-PLAZA-ISLA")]
    assert all(a["end"]==b["start"] for a,b in zip(chain,chain[1:]))
    assert edges["GEO-V-CUMBRE"]["start"] == edges["INT-BM-S03"]["end"]
    for code,incoming,opposite in [("BM","INT-BM-S03","INT-BM-N03"),("MM","INT-MM-S02","INT-MM-N04")]:
        link=edges[f"GEO-V-ENLACE-{code}"]
        assert link["direction"]=="both" and [link["start"],link["end"]]==[edges[incoming]["end"],edges[opposite]["end"]]
    assert min(distance_segment(areas["GEO-MIRADOR"]["center"],a,b) for r in world.roads if r.get("corridor")=="BM"
               for a,b in zip(r["geometry"],r["geometry"][1:])) > 300
    terrain = data("landscape")
    assert len(terrain["terrain"]) == len(world.render_terrain)
    assert len(terrain["trees"]) == len(world.trees)
    for [tone, a, b, c], (reference_tone, triangle) in zip(terrain["terrain"], world.render_terrain):
        assert tone == reference_tone and all(
            saved == [round(v, 3) for v in expected] for saved, expected in zip((terrain["terrainVertices"][i] for i in (a, b, c)), triangle))

    svg = ET.parse(root / "assets" / "world_2d.svg")
    elements = {el.get("id"): el for el in svg.iter()}
    for feature in [*world.roads, *world.blocks, *world.buildings, *world.parks, *world.pois]:
        if feature.get("kind") == "boat":
            assert feature["id"] not in elements
            continue
        expect = " ".join(f"{p[0]:.2f},{-p[1]:.2f}" for p in feature["polygon"])
        assert elements[feature["id"]].get("points") == expect, feature["id"]

    folder = root / "assets" / "models"
    assert {p.stem for p in folder.glob("*.glb")} == {"world","vehicles","road_equipment"}
    assert {p.stem for p in (root/"blender").glob("*.blend")} == {
        "SmartTraffic_World","SmartTraffic_Vehicles","SmartTraffic_RoadEquipment"}
    full = glb(folder / "world.glb")
    batches_by_name = batches(full)
    assert {n["extras"]["region"] for n in batches_by_name.values()} == {BAR, MAD, MAN, RURAL}
    assert "EXT_mesh_gpu_instancing" in full["extensionsUsed"]
    expected_tiles = {(int(sum(p[0] for p in face) / 3 // 425), int(sum(p[1] for p in face) / 3 // 425)) for _, face in world.render_terrain}
    terrain_tiles = {tuple(map(int, name.split("__")[2].split("_"))) for name in batches_by_name if name.endswith("__surface")}
    assert terrain_tiles == expected_tiles
    assert all(node["extras"]["layer"] != "vehicles" for node in batches_by_name.values())

    def catalog(name):
        doc = glb(folder / f"{name}.glb")
        nodes = doc["nodes"]
        ids = [node["extras"]["asset_id"] for node in nodes if "asset_id" in node.get("extras", {})]
        assert len(ids) == len(set(ids))
        return doc, ids

    models, vehicle_ids = catalog("vehicles")
    boats = {p["id"] for p in geography if p["kind"] == "boat"}
    assert boats <= set(vehicle_ids)
    assert sum("dimensions_m" in node.get("extras", {}) for node in models["nodes"]) == 22
    equipment, equipment_ids = catalog("road_equipment")
    lenses = [node for node in equipment["nodes"] if node.get("extras",{}).get("component") == "signal_light"]
    assert len(lenses) == 24 and len(equipment_ids) == 39
    assert all("emissiveFactor" in material for material in equipment["materials"] if "Lente" in material.get("name",""))
    for doc in (full, models, equipment):
        assert len(doc["scenes"]) == 1 and not doc.get("animations")
    walkers = validate_crowd(world,data("pedestrians"))
    print(json.dumps({"nodes": len(world.nodes), "edges": len(world.roads), "buildings": len(world.buildings),
                      "parks": len(world.parks), "terrainTiles": len(terrain_tiles), "vehicleModels": 22,
                      "roadEquipment": len(equipment_ids), "signalLenses": len(lenses), **walkers, **world.validation}, indent=2))


if __name__ == "__main__":
    main()
