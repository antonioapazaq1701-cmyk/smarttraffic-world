"""Generate both independent Blender catalogs and their web exports."""

import argparse
from pathlib import Path
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from catalog_equipment import create_catalog as equipment
from catalog_scene import preview
from catalog_vehicles import create_catalog as vehicles


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--skip-renders",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    output=args.output.resolve()
    for folder in ("blender","assets/models"):
        (output/folder).mkdir(parents=True,exist_ok=True)
    for build,name in [(vehicles,"vehicles"),(equipment,"road_equipment")]:
        build(bpy,output)
        if not args.skip_renders:
            preview(bpy,output/"renders"/f"{name}.png",1600)


if __name__=="__main__":
    main()
