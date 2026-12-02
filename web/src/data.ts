export type XY = [number, number];
export type XYZ = [number, number, number];
export type Point = XY | XYZ;
export type Bounds = [number, number, number, number];
export type Region = 'CITY_BARCELONA' | 'CITY_MANHATTAN' | 'CITY_MADRID' | 'INTERURBAN_ZONE';
export type Layer = 'terrain' | 'roads' | 'sidewalks' | 'buildings' | 'parks' | 'vegetation' | 'landmarks';
export type Layers = Record<Layer, boolean>;
export type MapFrame = { target: XYZ; span: number; verticalSpan: number };
type MapLabel = { kind: string; name: string; center: XY };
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
export type Node = { id: string; region: Region; coordinates: XYZ; type: string };
export type Landscape = { terrainVertices: XYZ[]; terrain: [number, number, number, number][]; features: { id: string; layer: 'median' | 'shoulders' | 'connections' | 'trails'; polygon: XYZ[] }[]; trees: [Region, number, number, number, number, number][]; palette: string[] };
export type Viewport = { x: number; y: number; metresPerPixel: number; width: number; height: number; bearing: number };
export type ViewAction = { id: number; type: 'zoom-in' | 'zoom-out' | 'reset' };
export type World = {
  network: { nodes: Node[]; edges: Road[] };
  buildings: Building[];
  parks: Park[];
  blocks: Feature[];
  regions: (Feature & { id: Region; name: string; bounds: Bounds; urbanBounds?: Bounds; urbanPolygon?: XY[] })[];
  metadata: { seed: number; bounds: Bounds; outline: XY[]; dimensions: { length: number; width: number; northernWidth: number; urbanGap: number }; frame: MapFrame; labels: MapLabel[] };
  landscape: Landscape;
  landmarks: Landmark[];
};

export const number = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 });
export const asset = (path: string) => `${import.meta.env.BASE_URL}${path}?v=5`;
export const layersDefault: Layers = { terrain: true, roads: true, sidewalks: true, buildings: true, parks: true, vegetation: true, landmarks: true };
async function json<T>(name: string): Promise<T> {
  const response = await fetch(asset(`datasets/${name}.json`));
  if (!response.ok) throw new Error(`No se pudo cargar ${name}.json (${response.status}).`);
  return response.json();
}

export async function loadWorld(): Promise<World> {
  const [network, buildings, parks, blocks, regions, metadata, landscape, landmarks] = await Promise.all([
    json<{ nodes: Node[]; edges: Omit<Road, 'kind'>[] }>('road_network'), json<Omit<Building, 'kind'>[]>('buildings'),
    json<Omit<Park, 'kind'>[]>('parks'), json<World['blocks']>('blocks'), json<World['regions']>('regions'),
    json<World['metadata']>('world_metadata'), json<Landscape>('landscape'),
    json<(Omit<Landmark, 'kind' | 'featureType'> & { kind: LandmarkType })[]>('points_of_interest'),
  ]);
  const typedRoads = network.edges.map(r => ({ ...r, kind: 'road' as const }));
  const typedBuildings = buildings.map(b => ({ ...b, kind: 'building' as const }));
  const typedParks = parks.map(p => ({ ...p, kind: 'park' as const }));
  const typedLandmarks = landmarks.map(p => ({ ...p, featureType: p.kind, kind: 'landmark' as const })).sort((a, b) => a.area - b.area);
  return { network: { nodes: network.nodes, edges: typedRoads }, buildings: typedBuildings, parks: typedParks,
    blocks, regions, metadata, landscape, landmarks: typedLandmarks.filter(p => p.featureType !== 'boat') };
}

export function fitScale(frame: MapFrame, width: number, height: number) {
  return Math.min(width / frame.span, height / frame.verticalSpan) * (width < 600 ? 0.91 : 0.93);
}
