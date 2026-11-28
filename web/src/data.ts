export type XY = [number, number];
export type XYZ = [number, number, number];
export type Point = XY | XYZ;
export type Bounds = [number, number, number, number];
export type Region = 'CITY_BARCELONA' | 'CITY_MANHATTAN' | 'INTERURBAN_ZONE';
export type Layer = 'terrain' | 'roads' | 'sidewalks' | 'buildings' | 'parks' | 'vegetation';
export type Layers = Record<Layer, boolean>;
export type LocationId = 'world' | 'barcelona' | 'manhattan' | 'highway' | 'central-park' | 'diagonal' | 'panorama';
export type Location = { id: LocationId; name: string; target: XYZ; span: number };
export type Feature = { id: string; region: Region; polygon: Point[] };
export type Building = Feature & { blockId: string; floors: number; height: number; base: number; style: string; color: string; area: number; kind: 'building' };
export type Road = Feature & { name: string; start: string; end: string; geometry: XYZ[]; width: number; length: number; lanes: number; type: 'street' | 'avenue' | 'highway' | 'connector'; direction: 'both' | 'eastbound' | 'westbound'; connections: string[]; kind: 'road' };
export type Park = Feature & { name: string; blockId: string; type: 'plaza' | 'park' | 'central'; paths: { geometry: XYZ[]; width: number }[]; water: Point[]; area: number; kind: 'park' };
export type Selection = Building | Road | Park;
export type Node = { id: string; region: Region; coordinates: XYZ; type: string };
export type Landscape = { terrainVertices: XYZ[]; terrain: [number, number, number, number][]; features: { id: string; layer: 'median' | 'shoulders' | 'connections' | 'trails'; polygon: XYZ[] }[]; trees: [Region, number, number, number, number, number][]; palette: string[] };
export type Viewport = { x: number; y: number; metresPerPixel: number; width: number; height: number; bearing: number };
export type ViewAction = { id: number; type: 'zoom-in' | 'zoom-out' | 'reset' | 'north' | 'focus' | 'pan'; point?: XY; span?: number };
export type Orientation = 'orbital' | 'iso' | 'top';
export type Quality = 'low' | 'medium' | 'high';
export type World = {
  network: { nodes: Node[]; edges: Road[] };
  buildings: Building[];
  parks: Park[];
  blocks: Feature[];
  regions: (Feature & { id: Region; name: string; bounds: Bounds; urbanBounds?: Bounds })[];
  metadata: { seed: number; bounds: Bounds; dimensions: { length: number; width: number; urbanGap: number }; locations: Location[] };
  landscape: Landscape;
  lookup: Map<string, Selection>;
  spatial: Map<string, Selection[]>;
};

export const regionNames: Record<Region, string> = { CITY_BARCELONA: 'Barcelona', CITY_MANHATTAN: 'Manhattan', INTERURBAN_ZONE: 'Corredor interurbano' };
export const roadTypes = { street: 'Calle', avenue: 'Avenida', highway: 'Carretera', connector: 'Acceso urbano' };
export const number = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 });
export const asset = (path: string) => `${import.meta.env.BASE_URL}${path}`;
export const layersDefault: Layers = { terrain: true, roads: true, sidewalks: true, buildings: true, parks: true, vegetation: true };
export const featureLayer = { building: 'buildings', road: 'roads', park: 'parks' } as const;

export function polygonBounds(points: Point[]): Bounds {
  const xs = points.map(p => p[0]);
  const ys = points.map(p => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

export function pointInPolygon(x: number, y: number, points: Point[]) {
  let inside = false;
  for (let i = 0, j = points.length - 1; i < points.length; j = i++) {
    const [a, b] = points[i];
    const [c, d] = points[j];
    if ((b > y) !== (d > y) && x < (c - a) * (y - b) / (d - b) + a) inside = !inside;
  }
  return inside;
}

function segmentDistance(x: number, y: number, a: Point, b: Point) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const total = dx * dx + dy * dy;
  const t = total ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / total)) : 0;
  return Math.hypot(x - a[0] - t * dx, y - a[1] - t * dy);
}

export function hit(world: World, x: number, y: number, layers: Layers, tolerance: number, kind?: Selection['kind']) {
  const candidates = world.spatial.get(`${Math.floor(x / 125)},${Math.floor(y / 125)}`) ?? [];
  let nearest: { feature: Selection; distance: number } | undefined;
  for (const item of candidates) {
    if (!layers[featureLayer[item.kind]] || (kind && item.kind !== kind)) continue;
    if (pointInPolygon(x, y, item.polygon)) return item;
    const d = Math.min(...item.polygon.map((p, i) => segmentDistance(x, y, p, item.polygon[(i + 1) % item.polygon.length])));
    if (d < tolerance && (!nearest || d < nearest.distance)) nearest = { feature: item, distance: d };
  }
  return nearest?.feature;
}

async function json<T>(name: string): Promise<T> {
  const response = await fetch(asset(`datasets/${name}.json`));
  if (!response.ok) throw new Error(`No se pudo cargar ${name}.json (${response.status}).`);
  return response.json();
}

export async function loadWorld(): Promise<World> {
  const [network, buildings, parks, blocks, regions, metadata, landscape] = await Promise.all([
    json<{ nodes: Node[]; edges: Omit<Road, 'kind'>[] }>('road_network'), json<Omit<Building, 'kind'>[]>('buildings'),
    json<Omit<Park, 'kind'>[]>('parks'), json<World['blocks']>('blocks'), json<World['regions']>('regions'),
    json<World['metadata']>('world_metadata'), json<Landscape>('landscape'),
  ]);
  const typedRoads = network.edges.map(r => ({ ...r, kind: 'road' as const }));
  const typedBuildings = buildings.map(b => ({ ...b, kind: 'building' as const }));
  const typedParks = parks.map(p => ({ ...p, kind: 'park' as const }));
  const lookup = new Map<string, Selection>();
  const spatial = new Map<string, Selection[]>();
  for (const item of [...typedBuildings, ...typedParks, ...typedRoads]) {
    lookup.set(item.id, item);
    const [x0, y0, x1, y1] = polygonBounds(item.polygon);
    for (let i = Math.floor((x0 - 27) / 125); i <= Math.floor((x1 + 27) / 125); i++) {
      for (let j = Math.floor((y0 - 27) / 125); j <= Math.floor((y1 + 27) / 125); j++) {
        const k = `${i},${j}`;
        const bin = spatial.get(k) ?? [];
        bin.push(item);
        spatial.set(k, bin);
      }
    }
  }
  return { network: { nodes: network.nodes, edges: typedRoads }, buildings: typedBuildings, parks: typedParks, blocks, regions, metadata, landscape, lookup, spatial };
}

export function fitScale(location: Location, width: number, height: number) {
  return Math.min(width / location.span, height / (location.span * (location.id === 'world' ? 0.45 : 0.86))) * (width < 600 ? 0.91 : 0.93);
}
