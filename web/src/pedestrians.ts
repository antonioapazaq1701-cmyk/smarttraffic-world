import { asset, type XYZ } from './data';

const turn = Math.PI * 2;
type Pedestrian = [id: string, offset: number, appearance: number, scale: number];
type RouteData = { geometry: XYZ[]; times: number[]; yaw: number[]; people: Pedestrian[] };
export type FigurePart = {
  name: string; color: number; swing: number; pivot: XYZ; vertices: XYZ[]; faces: number[][];
};
type CrowdData = {
  version: number;
  count: number;
  loopSeconds: number;
  rig: { parts: FigurePart[]; appearances: string[][]; stepLength: number; hip: number; lift: number };
  routes: RouteData[];
};

export type Pose = { x: number; y: number; z: number; heading: number; stride: number; appearance: number; scale: number };

function prepare(route: RouteData, stepLength: number) {
  const stations = [0];
  const headingChange = [];
  for (let i = 0; i < route.geometry.length; i++) {
    const next = (i + 1) % route.geometry.length;
    const [a,b,c] = route.geometry[i], [x,y,z] = route.geometry[next];
    stations.push(stations[i] + Math.hypot(x-a,y-b,z-c));
    const delta = route.yaw[next] - route.yaw[i];
    headingChange.push(Math.atan2(Math.sin(delta),Math.cos(delta)));
  }
  const length = stations[stations.length-1];
  return {
    ...route, stations, headingChange, period: route.times[route.times.length-1], length,
    strides: route.people.map(([, , , scale]) => Math.max(1, Math.round(length / (stepLength * scale)))),
  };
}

export class Crowd {
  readonly count: number;
  readonly rig: CrowdData['rig'];
  private readonly loopSeconds: number;
  private readonly routes: ReturnType<typeof prepare>[];

  constructor(data: CrowdData) {
    this.count = data.count;
    this.rig = data.rig;
    this.loopSeconds = data.loopSeconds;
    this.routes = data.routes.map(route => prepare(route,data.rig.stepLength));
  }

  each(elapsed: number, visit: (p: Pose) => void) {
    const pose: Pose = { x: 0, y: 0, z: 0, heading: 0, stride: 0, appearance: 0, scale: 1 };
    const time = elapsed % this.loopSeconds;
    for (const route of this.routes) {
      const { geometry, times, period, people, stations, yaw, headingChange, strides, length } = route;
      for (let person = 0; person < people.length; person++) {
        const [,offset,appearance,scale] = people[person];
        const tick = (time + offset) % period;
        let i = 0, hi = geometry.length;
        while (i + 1 < hi) {
          const middle = (i + hi) >>> 1;
          if (times[middle] <= tick) i = middle;
          else hi = middle;
        }
        const a = geometry[i], b = geometry[(i+1) % geometry.length];
        const fraction = (tick-times[i])/(times[i+1]-times[i]);
        pose.x = a[0] + (b[0]-a[0])*fraction;
        pose.y = a[1] + (b[1]-a[1])*fraction;
        pose.z = a[2] + (b[2]-a[2])*fraction;
        pose.heading = yaw[i] + headingChange[i]*fraction;
        const distance = stations[i] + (stations[i+1]-stations[i])*fraction;
        pose.stride = distance / length * strides[person] * turn + person * 1.7;
        pose.appearance = appearance;
        pose.scale = scale;
        visit(pose);
      }
    }
  }
}

export async function loadCrowd(signal: AbortSignal) {
  const response = await fetch(asset('datasets/pedestrians.json'),{ signal });
  if (!response.ok) throw new Error(`No se pudieron cargar los peatones (${response.status}).`);
  const data = await response.json() as CrowdData;
  if (data.version !== 1) throw new Error('Versión de recorridos peatonales desconocida.');
  return new Crowd(data);
}

export class WalkingClock {
  private start = performance.now();
  private elapsed = 0;

  constructor(private running: boolean) {}

  get playing() { return this.running; }

  at(now: number) {
    return this.elapsed + (this.running ? Math.max(0,now-this.start) / 1000 : 0);
  }

  play(playing: boolean) {
    if (playing === this.running) return;
    const now = performance.now();
    this.elapsed = this.at(now);
    this.start = now;
    this.running = playing;
  }
}

export type PedestrianView = { crowd: Crowd; clock: WalkingClock; playing: boolean };
