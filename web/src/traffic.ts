import type { Region } from './data';

export type VehicleModel = { id: string; name: string; length: number; width: number; height: number; colors: string[]; asset: string };
export type Vehicle = { id: string; model: string; routeId: string; phase: number; color: string };
export type Pose = [x: number, y: number, z: number, heading: number];
type Route = { id: string; name: string; region: Region; duration: number; points: Pose[]; times: number[] };
export type TrafficData = { cycleSeconds: number; models: VehicleModel[]; routes: Route[]; vehicles: Vehicle[] };

function sample(route: Route, time: number): Pose {
  const t = time % route.duration;
  let lo = 0, hi = route.times.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >>> 1;
    if (route.times[mid] <= t) lo = mid;
    else hi = mid;
  }
  const fraction = (t - route.times[lo]) / (route.times[hi] - route.times[lo]);
  const a = route.points[lo], b = route.points[hi];
  const delta = Math.atan2(Math.sin(b[3] - a[3]), Math.cos(b[3] - a[3]));
  return [a[0] + (b[0] - a[0]) * fraction, a[1] + (b[1] - a[1]) * fraction,
    a[2] + (b[2] - a[2]) * fraction, a[3] + delta * fraction];
}

export class TrafficClock {
  private at = performance.now();
  private offset = 0;
  private rate = 1;
  private listeners = new Set<() => void>();
  private fleet: { vehicle: Vehicle; model: VehicleModel; route: Route }[];

  constructor(data: TrafficData, public playing: boolean) {
    const models = new Map(data.models.map(item => [item.id, item]));
    const routes = new Map(data.routes.map(item => [item.id, item]));
    this.fleet = data.vehicles.map(vehicle => ({ vehicle, model: models.get(vehicle.model)!, route: routes.get(vehicle.routeId)! }));
    this.period = data.cycleSeconds;
  }

  private readonly period: number;

  time(now: number) {
    return (this.offset + (this.playing ? Math.max(0, now - this.at) * this.rate / 1000 : 0)) % this.period;
  }

  configure(playing: boolean, speed: number) {
    if (playing === this.playing && speed === this.rate) return;
    const now = performance.now();
    this.offset = this.time(now);
    this.at = now;
    this.playing = playing;
    this.rate = speed;
    for (const listener of this.listeners) listener();
  }

  subscribe(listener: () => void) {
    this.listeners.add(listener);
    return () => { this.listeners.delete(listener); };
  }

  each(now: number, visit: (vehicle: Vehicle, model: VehicleModel, pose: Pose) => void) {
    const elapsed = this.time(now);
    for (const { vehicle, model, route } of this.fleet) visit(vehicle, model, sample(route, elapsed + vehicle.phase));
  }
}
