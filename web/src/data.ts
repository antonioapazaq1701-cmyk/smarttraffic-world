import type { TrafficData } from './traffic';

export type XY = [number, number];
export type XYZ = [number, number, number];
export type Point = XY | XYZ;
export type Bounds = [number, number, number, number];
export type Region = 'CITY_BARCELONA' | 'CITY_MANHATTAN' | 'CITY_MADRID' | 'INTERURBAN_ZONE';
export type Layer = 'terrain' | 'roads' | 'sidewalks' | 'buildings' | 'parks' | 'vegetation' | 'vehicles' | 'landmarks';
export type Layers = Record<Layer, boolean>;
export type LocationId = 'world' | 'barcelona' | 'manhattan' | 'madrid' | 'highway' | 'central-park' | 'retiro' | 'glorieta' | 'diagonal' | 'panorama'
  | 'lake' | 'islands' | 'bridge' | 'lookout' | 'tunnel' | 'camp' | 'bernabeu' | 'island' | 'university';
export type Location = { id: LocationId; name: string; target: XYZ; span: number; verticalSpan?: number };
export type Feature = { id: string; region: Region; polygon: Point[] };
export type Building = Feature & { blockId: string; floors: number; height: number; base: number; style: string; color: string; area: number; kind: 'building' };
export type Road = Feature & { name: string; start: string; end: string; geometry: XYZ[]; width: number; length: number; lanes: number;
  type: 'street' | 'avenue' | 'highway' | 'connector' | 'roundabout'; direction: 'both' | 'eastbound' | 'westbound' | 'northbound' | 'southbound' | 'counterclockwise';
  destination?: Region; structureId?: string; connections: string[]; kind: 'road' };
export type Park = Feature & { name: string; blockId: string; type: 'plaza' | 'park' | 'central' | 'retreat'; paths: { geometry: XYZ[]; width: number }[]; water: Point[]; area: number; elevation: number; kind: 'park' };
type LandmarkType = 'lake' | 'river' | 'stadium' | 'mountain' | 'lookout' | 'tunnel' | 'bridge' | 'boat' | 'pier' | 'islands' | 'island' | 'hospital' | 'school' | 'university' | 'library' | 'sports';
export type Landmark = Feature & { kind: 'landmark'; featureType: LandmarkType; name: string; elevation: number; area: number;
  paths?: XYZ[][]; fingers?: XYZ[][]; walkways?: XYZ[][]; shoreBands?: XY[][]; heading?: number; blockId?: string;
  structures?: { id: string; role: string; polygon: XY[]; height: number }[];
  center?: XY; dimensions?: XY; style?: string; geometry?: XYZ[]; islands?: [number, number, number, number][]; roadIds?: string[] };
export type Selection = Building | Road | Park | Landmark;
export type Node = { id: string; region: Region; coordinates: XYZ; type: string };
export type Landscape = { terrainVertices: XYZ[]; terrain: [number, number, number, number][]; features: { id: string; layer: 'median' | 'shoulders' | 'connections' | 'trails'; polygon: XYZ[] }[]; trees: [Region, number, number, number, number, number][]; palette: string[] };
export type Viewport = { x: number; y: number; metresPerPixel: number; width: number; height: number; bearing: number };
export type ViewAction = { id: number; type: 'zoom-in' | 'zoom-out' | 'reset' | 'north' | 'focus' | 'pan'; point?: XY; span?: number; elevation?: number };
export type Orientation = 'orbital' | 'iso' | 'top';
export type Quality = 'low' | 'medium' | 'high';
export type World = {
  network: { nodes: Node[]; edges: Road[] };
  buildings: Building[];
  parks: Park[];
  blocks: Feature[];
  regions: (Feature & { id: Region; name: string; bounds: Bounds; urbanBounds?: Bounds; urbanPolygon?: XY[] })[];
  metadata: { seed: number; bounds: Bounds; outline: XY[]; dimensions: { length: number; width: number; northernWidth: number; urbanGap: number }; locations: Location[] };
  landscape: Landscape;
  traffic: TrafficData;
  landmarks: Landmark[];
  lookup: Map<string, Selection>;
  spatial: Map<string, Selection[]>;
};

export const regionNames: Record<Region, string> = { CITY_BARCELONA: 'Barcelona', CITY_MANHATTAN: 'Manhattan', CITY_MADRID: 'Madrid', INTERURBAN_ZONE: 'Corredor interurbano' };
export const roadTypes = { street: 'Calle', avenue: 'Avenida', highway: 'Carretera', connector: 'Acceso urbano', roundabout: 'Glorieta' };
export const number = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 });
export const asset = (path: string) => `${import.meta.env.BASE_URL}${path}?v=4`;
export const layersDefault: Layers = { terrain: true, roads: true, sidewalks: true, buildings: true, parks: true, vegetation: true, vehicles: true, landmarks: true };
export const featureLayer = { building: 'buildings', road: 'roads', park: 'parks', landmark: 'landmarks' } as const;
export const landmarkTypes: Record<LandmarkType, string> = { lake: 'Lago', river: 'Río', stadium: 'Estadio', mountain: 'Montaña', lookout: 'Parque mirador',
  tunnel: 'Túnel de doble tubo', bridge: 'Puente', boat: 'Lancha', pier: 'Embarcadero', islands: 'Islas flotantes', island: 'Isla natural', hospital: 'Hospital', school: 'Colegio',
  university: 'Campus universitario', library: 'Biblioteca y laboratorios', sports: 'Recinto deportivo' };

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
    if (item.kind === 'landmark' && item.featureType === 'pier') {
      if (item.fingers?.some(([a,b]) => segmentDistance(x,y,a,b) <= 1.7)) return item;
      const head = item.geometry?.at(-1);
      if (head && ((x-head[0])/10)**2 + ((y-head[1])/8)**2 <= 1) return item;
    }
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
  const [network, buildings, parks, blocks, regions, metadata, landscape, traffic, landmarks] = await Promise.all([
    json<{ nodes: Node[]; edges: Omit<Road, 'kind'>[] }>('road_network'), json<Omit<Building, 'kind'>[]>('buildings'),
    json<Omit<Park, 'kind'>[]>('parks'), json<World['blocks']>('blocks'), json<World['regions']>('regions'),
    json<World['metadata']>('world_metadata'), json<Landscape>('landscape'), json<TrafficData>('traffic'),
    json<(Omit<Landmark, 'kind' | 'featureType'> & { kind: LandmarkType })[]>('points_of_interest'),
  ]);
  const typedRoads = network.edges.map(r => ({ ...r, kind: 'road' as const }));
  const typedBuildings = buildings.map(b => ({ ...b, kind: 'building' as const }));
  const typedParks = parks.map(p => ({ ...p, kind: 'park' as const }));
  const typedLandmarks = landmarks.map(p => ({ ...p, featureType: p.kind, kind: 'landmark' as const })).sort((a, b) => a.area - b.area);
  const terrainFeature = (item: Landmark) => ['mountain', 'tunnel'].includes(item.featureType);
  const lookup = new Map<string, Selection>();
  const spatial = new Map<string, Selection[]>();
  for (const item of [...typedBuildings, ...typedParks, ...typedLandmarks.filter(p => !terrainFeature(p)), ...typedRoads, ...typedLandmarks.filter(terrainFeature)]) {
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
  return { network: { nodes: network.nodes, edges: typedRoads }, buildings: typedBuildings, parks: typedParks, blocks, regions, metadata, landscape, traffic, landmarks: typedLandmarks, lookup, spatial };
}

export function fitScale(location: Location, width: number, height: number) {
  return Math.min(width / location.span, height / (location.verticalSpan ?? location.span * 0.86)) * (width < 600 ? 0.91 : 0.93);
}
