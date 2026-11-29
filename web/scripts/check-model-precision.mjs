import { readFile } from 'node:fs/promises';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const data = await readFile(new URL('../../assets/models/manhattan.glb', import.meta.url));
const jsonEnd = 20 + data.readUInt32LE(12);
const gltf = JSON.parse(data.subarray(20, jsonEnd));
const binary = data.subarray(jsonEnd + 8);
await MeshoptDecoder.ready;

function height(layer, nominal) {
  const node = gltf.nodes.find(n => n.name.startsWith(`CITY_MANHATTAN__${layer}__4_1__`));
  const accessors = gltf.meshes[node.mesh].primitives.map(p => gltf.accessors[p.attributes.POSITION]);
  const accessor = accessors.find(a => Math.abs(a.max[1] - nominal) < 1e-5);
  const extension = gltf.bufferViews[accessor.bufferView].extensions.EXT_meshopt_compression;
  const { count, byteStride, byteOffset, byteLength, mode, filter } = extension;
  const decoded = new Uint8Array(count * byteStride);
  MeshoptDecoder.decodeGltfBuffer(decoded, count, byteStride, binary.subarray(byteOffset, byteOffset + byteLength), mode, filter);
  const vertices = new DataView(decoded.buffer);
  return Math.max(...Array.from({ length: count }, (_, i) => vertices.getFloat32(i * byteStride + 4, true)));
}

const metadata = JSON.parse(await readFile(new URL('../../data/world_metadata.json', import.meta.url), 'utf8'));
const base = metadata.cityElevations.CITY_MANHATTAN;
const sidewalk = height('sidewalks', base + 0.52);
const lawn = height('parks', base + 0.55);
const trail = height('parks', base + 0.59);
if (Math.abs(sidewalk - base - 0.52) > 0.002 || Math.abs(lawn - base - 0.55) > 0.002 || Math.abs(trail - base - 0.59) > 0.002) {
  throw new Error(`Capas de Parque Central fuera de tolerancia: ${[sidewalk, lawn, trail].join(', ')} m.`);
}
console.log({ sidewalk, lawn, trail });
