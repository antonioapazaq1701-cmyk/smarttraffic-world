"""Validate the generated artefacts and alignment without opening Blender."""

import json
import struct
import xml.etree.ElementTree as ET

from generate_world import parse_args
from world_data import BAR, MAD, MAN, RURAL, Territory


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
    traffic = data("traffic")
    assert traffic == json.loads(json.dumps(world.traffic))
    geography = data("points_of_interest")
    assert geography == json.loads(json.dumps(world.pois))
    from geography import enclosed
    areas = {p["id"]: p for p in geography}
    lake = areas["GEO-LAGO"]["polygon"]
    assert all(all(enclosed(p, lake) for p in boat["polygon"]) for boat in geography if boat["kind"] == "boat")
    assert all(enclosed(areas[k]["geometry"][-1], lake) for k in ("GEO-RIO", "GEO-MUELLE-1", "GEO-MUELLE-2"))
    river = areas["GEO-RIO"]["geometry"]
    assert all(a[2] >= b[2] for a, b in zip(river, river[1:])), "El río debe descender hacia el lago"
    edge_ids = {r["id"] for r in network["edges"]}
    assert all(set(p.get("roadIds", ())) <= edge_ids for p in geography)
    terrain = data("landscape")
    assert len(terrain["terrain"]) == len(world.render_terrain)
    assert len(terrain["trees"]) == len(world.trees)
    for [tone, a, b, c], (reference_tone, triangle) in zip(terrain["terrain"], world.render_terrain):
        assert tone == reference_tone and all(
            saved == [round(v, 3) for v in expected] for saved, expected in zip((terrain["terrainVertices"][i] for i in (a, b, c)), triangle))

    svg = ET.parse(root / "assets" / "world_2d.svg")
    elements = {el.get("id"): el for el in svg.iter()}
    for feature in [*world.roads, *world.blocks, *world.buildings, *world.parks, *world.pois]:
        expect = " ".join(f"{p[0]:.2f},{-p[1]:.2f}" for p in feature["polygon"])
        assert elements[feature["id"]].get("points") == expect, feature["id"]

    folder = root / "assets" / "models"
    full = glb(folder / "world.glb")
    overview = glb(folder / "world_overview.glb")
    full_batches = batches(full)
    assert {n["extras"]["region"] for n in batches(overview).values()} == {BAR, MAD, MAN, RURAL}
    assert "EXT_mesh_gpu_instancing" in overview["extensionsUsed"]
    assert (folder / "world_overview.glb").stat().st_size < (folder / "world.glb").stat().st_size
    regional_surfaces = set()
    expected_tiles = {(int(sum(p[0] for p in face) / 3 // 425), int(sum(p[1] for p in face) / 3 // 425)) for _, face in world.render_terrain}
    for model in (full_batches, batches(overview)):
        terrain_tiles = {tuple(map(int, name.split('__')[2].split('_'))) for name in model if name.endswith('__surface')}
        assert terrain_tiles == expected_tiles, 'A terrain tile is absent from the export'
    for model, region in [("barcelona", BAR), ("manhattan", MAN), ("madrid", MAD), ("highway", RURAL), ("landscape", RURAL)]:
        doc = glb(folder / f"{model}.glb")
        for name, node in batches(doc).items():
            layer = node["extras"]["layer"]
            assert node["extras"]["region"] == region, name
            assert model not in ("highway", "landscape") or (layer == "roads") == (model == "highway"), name
            if layer == "vegetation":
                continue
            original = full_batches[name]
            for key in ("matrix", "translation", "rotation", "scale"):
                assert original.get(key) == node.get(key), (name, key)
            regional_surfaces.add(name)
    assert regional_surfaces == {name for name, batch in full_batches.items() if batch["extras"]["layer"] != "vegetation"}
    catalog = glb(folder / "vehicles.glb")
    expected_models = {model["id"] for model in traffic["models"]}
    assert {node["extras"]["model_id"] for node in catalog["nodes"]} == expected_models
    for model in traffic["models"]:
        individual = glb(folder / model["asset"])
        assert len(individual["nodes"]) == 1 and individual["nodes"][0]["extras"]["model_id"] == model["id"]
        assert "translation" not in individual["nodes"][0]
    assert (root / "blender" / "smarttraffic.blend").stat().st_size > 1000
    assert len(list((root / "renders").glob("*.png"))) >= 7
    print(json.dumps({"nodes": len(world.nodes), "edges": len(world.roads), "buildings": len(world.buildings), "parks": len(world.parks),
                      "trees": len(world.trees), "alignedGltfSurfaceBatches": len(regional_surfaces), **world.validation,
                      "vehicles": len(traffic["vehicles"]), "vehicleModels": len(expected_models), "pointsOfInterest": len(geography), **traffic["validation"]}, indent=2))


if __name__ == "__main__":
    main()
