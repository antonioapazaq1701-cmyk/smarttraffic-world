import { Component, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { Canvas, events, useFrame, useThree, type RootState, type ThreeEvent } from '@react-three/fiber';
import { Line, OrbitControls, type OrbitControlsProps } from '@react-three/drei';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { Color, DirectionalLight, DynamicDrawUsage, Frustum, InstancedMesh, LinearToneMapping, Material, Matrix4, Mesh, Object3D, OrthographicCamera, PerspectiveCamera, Sphere, Texture, Vector3 } from 'three';
import { asset, featureLayer, fitScale, hit, type World, type Location, type Layers, type Selection, type ViewAction, type Viewport, type Orientation, type Quality, type Region, type Layer } from './data';
import type { ElementRef } from 'react';
import type { TrafficClock, Vehicle } from './traffic';

type Props = { world: World; location: Location; layers: Layers; selection?: Selection; action?: ViewAction; orientation: Orientation; quality: Quality; traffic: TrafficClock;
  onSelect: (item?: Selection) => void; onViewport: (viewport: Viewport) => void; onFallback: () => void };

type Model = { scene: Object3D; roots: { object: Object3D; layer: Layer; region: Region }[]; users: number; retired: boolean; disposed: boolean };
const modelFiles: Record<Region, string> = { CITY_BARCELONA: 'barcelona', CITY_MANHATTAN: 'manhattan', CITY_MADRID: 'madrid', INTERURBAN_ZONE: 'landscape' };
const dprLimits = { low: 1, medium: 1.35, high: 1.85 } as const;

function dispose(scene: Object3D) {
  const materials = new Set<Material>(), textures = new Set<Texture>(), geometries = new Set<Mesh['geometry']>();
  scene.traverse(node => {
    if (!(node instanceof Mesh)) return;
    geometries.add(node.geometry);
    for (const material of Array.isArray(node.material) ? node.material : [node.material]) materials.add(material);
  });
  for (const material of materials) {
    for (const value of Object.values(material)) if (value instanceof Texture) textures.add(value);
    material.dispose();
  }
  for (const texture of textures) { texture.dispose(); if (texture.image instanceof ImageBitmap) texture.image.close(); }
  for (const geometry of geometries) geometry.dispose();
}

function releaseUnused(model: Model) {
  if (!model.retired || model.users || model.disposed) return;
  // The Canvas reconciles separately from the HTML tree. Release after its mesh detaches.
  requestAnimationFrame(() => {
    if (model.users || model.disposed) return;
    model.disposed = true;
    dispose(model.scene);
  });
}

function useModel(name?: string) {
  const [result, setResult] = useState<{ name: string; model?: Model; error?: boolean }>();
  useEffect(() => {
    if (!name) return;
    let active = true;
    let owned: Model | undefined;
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    loader.loadAsync(asset(`models/${name}.glb`)).then(gltf => {
      if (!active) { dispose(gltf.scene); return; }
      const roots: Model['roots'] = [];
      gltf.scene.traverse(node => {
        if (node.userData.layer && node.userData.region) roots.push({ object: node, layer: node.userData.layer, region: node.userData.region });
        if (node instanceof Mesh) {
          node.castShadow = !node.name.includes('terrain');
          node.receiveShadow = true;
          if ('computeBoundingSphere' in node) (node as Mesh & { computeBoundingSphere: () => void }).computeBoundingSphere();
        }
      });
      owned = { scene: gltf.scene, roots, users: 0, retired: false, disposed: false };
      setResult({ name, model: owned });
    }).catch(() => { if (active) setResult({ name, error: true }); });
    return () => {
      active = false;
      if (owned) { owned.retired = true; releaseUnused(owned); }
    };
  }, [name]);
  return result?.name === name && !result?.model?.retired ? result : undefined;
}

function useModelReference(model: Model) {
  useLayoutEffect(() => {
    model.users += 1;
    return () => { model.users -= 1; releaseUnused(model); };
  }, [model]);
}

function ModelLayer({ model, layers, hidden }: { model: Model; layers: Layers; hidden?: Region }) {
  const invalidate = useThree(s => s.invalidate);
  const gl = useThree(s => s.gl);
  useModelReference(model);
  useLayoutEffect(() => {
    for (const { object, layer, region } of model.roots) {
      object.visible = layers[layer] && (region !== hidden || (region === 'INTERURBAN_ZONE' && layer === 'roads'));
      if (object.visible) object.layers.enable(0);
    }
    gl.shadowMap.needsUpdate = true;
    invalidate();
    return () => { gl.shadowMap.needsUpdate = true; };
  }, [model, layers, hidden, invalidate, gl]);
  return model.retired ? null : <primitive object={model.scene} dispose={null} />;
}

function VehicleInstances({ model, clock, vehicles, quality }: { model: Model; clock: TrafficClock; vehicles: Vehicle[]; quality: Quality }) {
  useModelReference(model);
  const invalidate = useThree(s => s.invalidate);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const batches = useMemo(() => {
    const group = new Object3D();
    const byKind = new Map<string, { count: number; colors: string[]; parts: { mesh: InstancedMesh; relative: Matrix4; body: boolean }[] }>();
    const parts: InstancedMesh[] = [];
    if (model.retired) return { group, byKind, parts };
    model.scene.updateMatrixWorld(true);
    for (const item of model.scene.children) {
      const kind = item.userData.model_id;
      const fleet = vehicles.filter(vehicle => vehicle.model === kind);
      if (!fleet.length) continue;
      const inverse = item.matrixWorld.clone().invert();
      const instances: { mesh: InstancedMesh; relative: Matrix4; body: boolean }[] = [];
      item.traverse(node => {
        if (!(node instanceof Mesh)) return;
        const mesh = new InstancedMesh(node.geometry, node.material, fleet.length);
        mesh.instanceMatrix.setUsage(DynamicDrawUsage);
        mesh.frustumCulled = false;
        mesh.receiveShadow = true;
        const material = Array.isArray(node.material) ? node.material[0] : node.material;
        const body = material.name === 'Vehicle Body';
        if (body) mesh.setColorAt(0, new Color());
        mesh.count = 0;
        const relative = new Matrix4().multiplyMatrices(inverse, node.matrixWorld);
        group.add(mesh);
        parts.push(mesh);
        instances.push({ mesh, relative, body });
      });
      byKind.set(kind, { count: 0, colors: [], parts: instances });
    }
    return { group, byKind, parts };
  }, [model, vehicles]);
  const transform = useMemo(() => new Object3D(), []);
  const matrix = useMemo(() => new Matrix4(), []);
  const frustum = useMemo(() => new Frustum(), []);
  const sphere = useMemo(() => new Sphere(), []);
  const tint = useMemo(() => new Color(), []);
  const interval = quality === 'low' ? 1000 / 24 : quality === 'high' ? 1000 / 45 : 1000 / 30;
  useLayoutEffect(() => {
    const release = clock.subscribe(invalidate);
    invalidate();
    return () => {
      release();
      clearTimeout(timer.current);
      timer.current = undefined;
      for (const batch of batches.parts) batch.dispose();
    };
  }, [batches, clock, invalidate]);
  useFrame(({camera}) => {
    const now = performance.now();
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    for (const batch of batches.byKind.values()) batch.count = 0;
    clock.each(now, (vehicle, model, [x, y, z, heading]) => {
      sphere.center.set(x, z + model.height / 2, -y);
      sphere.radius = (model.length + model.height) / 2;
      if (!frustum.intersectsSphere(sphere)) return;
      const batch = batches.byKind.get(vehicle.model);
      if (!batch) return;
      const index = batch.count++;
      transform.position.set(x, z, -y);
      transform.rotation.y = heading;
      transform.updateMatrix();
      const recolor = batch.colors[index] !== vehicle.color;
      if (recolor) tint.set(vehicle.color);
      for (const { mesh, relative, body } of batch.parts) {
        mesh.setMatrixAt(index, matrix.multiplyMatrices(transform.matrix, relative));
        if (body && recolor) {
          mesh.setColorAt(index, tint);
          mesh.instanceColor!.needsUpdate = true;
        }
      }
      batch.colors[index] = vehicle.color;
    });
    for (const batch of batches.byKind.values()) {
      for (const { mesh } of batch.parts) {
        mesh.count = batch.count;
        if (batch.count) {
          mesh.instanceMatrix.clearUpdateRanges();
          mesh.instanceMatrix.addUpdateRange(0, batch.count * 16);
          mesh.instanceMatrix.needsUpdate = true;
        }
      }
    }
    if (clock.playing && !timer.current) {
      timer.current = setTimeout(() => {
        timer.current = undefined;
        if (clock.playing) invalidate();
      }, interval);
    }
  });
  return model.retired ? null : <primitive object={batches.group} dispose={null} />;
}

function visible(node: Object3D) {
  for (let current: Object3D | null = node; current; current = current.parent) if (!current.visible) return false;
  return true;
}

const filteredEvents = (store: Parameters<typeof events>[0]) => ({ ...events(store), filter: (intersections: ReturnType<RootState['raycaster']['intersectObjects']>) => intersections.filter(i => visible(i.object)) });
const toThree = (x: number, y: number, z: number) => new Vector3(x, z, -y);

function setupCameras() {
  const perspective = new PerspectiveCamera(44, 1, 0.25, 38000);
  const ortho = new OrthographicCamera(-1, 1, 1, -1, 0.5, 38000);
  perspective.position.set(0, 3000, 4000);
  ortho.position.copy(perspective.position);
  return { perspective, ortho };
}

function CameraRig({ location, orientation, action, quality, onView }: Pick<Props, 'location' | 'orientation' | 'action' | 'quality'> & { onView: (v: Viewport) => void }) {
  const set = useThree(state => state.set);
  const invalidate = useThree(state => state.invalidate);
  const size = useThree(state => state.size);
  const gl = useThree(state => state.gl);
  const s = { set, invalidate, size };
  const cameras = useMemo(setupCameras, []);
  const camera = orientation === 'orbital' ? cameras.perspective : cameras.ortho;
  const controls = useRef<ElementRef<typeof OrbitControls>>(null);
  const light = useRef<DirectionalLight>(null);
  const target = useMemo(() => new Object3D(), []);
  const last = useRef({ time: 0, shadowX: Infinity, shadowZ: Infinity, radius: 0 });
  const lastView = useRef<Viewport | undefined>(undefined);
  const animation = useRef<{ from: Vector3; targetFrom: Vector3; to: Vector3; targetTo: Vector3; zoom: number; startZoom: number; start: number; duration: number } | null>(null);
  const made = useRef(false);
  const priorCamera = useRef<typeof camera>(camera);

  function applyDimensions() {
    cameras.perspective.aspect = s.size.width / Math.max(1, s.size.height);
    cameras.perspective.updateProjectionMatrix();
    cameras.ortho.left = -s.size.width / 2; cameras.ortho.right = s.size.width / 2;
    cameras.ortho.top = s.size.height / 2; cameras.ortho.bottom = -s.size.height / 2;
    cameras.ortho.updateProjectionMatrix();
  }

  function move(to: Vector3, targetTo: Vector3, zoom: number, now = false) {
    const ctl = controls.current;
    if (!ctl) return;
    animation.current = { from: camera.position.clone(), targetFrom: ctl.target.clone(), to, targetTo, zoom, startZoom: camera.zoom,
      start: performance.now(), duration: now || matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 660 };
    s.invalidate();
  }

  function preset(now = false, nextOrientation = orientation) {
    const [x, y, z] = location.target;
    const scale = fitScale(location, s.size.width, s.size.height);
    const targetTo = toThree(x, y, z);
    const visibleHeight = s.size.height / Math.max(0.001, scale);
    const dist = visibleHeight * 0.55 / Math.tan(44 * Math.PI / 360);
    if (nextOrientation === 'orbital' && location.id === 'panorama') {
      const eye = toThree(x - 20, y - 7.5, z + 2.45);
      move(eye, toThree(x + 125, y - 17, z + 6), 1, now);
      return;
    }
    const angle = nextOrientation === 'top' ? new Vector3(0, 1, 0.0001) : nextOrientation === 'iso' ? new Vector3(0.74, 1, 0.74) : new Vector3(0.12, 1.01, 1);
    move(targetTo.clone().addScaledVector(angle.normalize(), dist), targetTo, camera instanceof OrthographicCamera ? scale : 1, now);
  }

  useLayoutEffect(() => {
    applyDimensions();
    if (priorCamera.current !== camera) {
      camera.position.copy(priorCamera.current.position);
      camera.quaternion.copy(priorCamera.current.quaternion);
      priorCamera.current = camera;
    }
    s.set({ camera });
    preset(!made.current);
    made.current = true;
  }, [camera, s.size.width, s.size.height]);

  useEffect(() => { preset(!made.current); }, [location]);
  useEffect(() => { gl.shadowMap.needsUpdate = true; invalidate(); }, [quality, gl, invalidate]);
  useEffect(() => {
    if (!action || !controls.current) return;
    const ctl = controls.current;
    const current = ctl.target.clone();
    if (action.type === 'reset') { preset(); return; }
    if (action.type === 'north') {
      const offset = camera.position.clone().sub(current);
      move(current.clone().add(new Vector3(0, offset.y, Math.max(0.0001, Math.hypot(offset.x, offset.z)))), current, camera.zoom);
      return;
    }
    if ((action.type === 'pan' || action.type === 'focus') && action.point) {
      const next = toThree(action.point[0], action.point[1], action.type === 'focus' ? action.elevation ?? 5 : current.y);
      let offset = camera.position.clone().sub(current);
      let zoom = camera.zoom;
      if (action.span) {
        if (camera instanceof OrthographicCamera) zoom = Math.min(28, Math.min(s.size.width, s.size.height) / action.span);
        else offset = offset.normalize().multiplyScalar(action.span / Math.tan(44 * Math.PI / 360));
      }
      move(next.clone().add(offset), next, zoom);
    } else if (action.type === 'zoom-in' || action.type === 'zoom-out') {
      const factor = action.type === 'zoom-in' ? 1.38 : 1 / 1.38;
      if (camera instanceof OrthographicCamera) move(camera.position.clone(), current, Math.max(0.025, Math.min(28, camera.zoom * factor)));
      else {
        const position = camera.position.clone().sub(current);
        position.setLength(Math.max(5, Math.min(16500, position.length() / factor)));
        move(position.add(current), current, 1);
      }
    }
  }, [action]);

  useFrame(() => {
    const ctl = controls.current;
    if (!ctl) return;
    const now = performance.now();
    const motion = animation.current;
    if (motion) {
      const t = motion.duration ? Math.min(1, (now - motion.start) / motion.duration) : 1;
      const eased = t * t * (3 - 2 * t);
      camera.position.lerpVectors(motion.from, motion.to, eased);
      ctl.target.lerpVectors(motion.targetFrom, motion.targetTo, eased);
      camera.zoom = motion.startZoom * Math.pow(motion.zoom / motion.startZoom, eased);
      camera.updateProjectionMatrix();
      ctl.update();
      if (t < 1) s.invalidate();
      else animation.current = null;
    }
    const distance = camera.position.distanceTo(ctl.target);
    const metresPerPixel = camera instanceof OrthographicCamera ? 1 / camera.zoom : 2 * distance * Math.tan(44 * Math.PI / 360) / Math.max(1, s.size.height);
    const was = lastView.current;
    const bearing = (Math.atan2(camera.position.x - ctl.target.x, camera.position.z - ctl.target.z) * 180 / Math.PI + 360) % 360;
    if ((!animation.current || now - last.current.time > 45) && (!was || Math.abs(was.x - ctl.target.x) > .25 || Math.abs(was.y + ctl.target.z) > .25
        || Math.abs(metresPerPixel - was.metresPerPixel) > .004 || Math.abs(bearing - was.bearing) > .2 || was.width !== s.size.width || was.height !== s.size.height)) {
      last.current.time = now;
      lastView.current = { x: ctl.target.x, y: -ctl.target.z, metresPerPixel, width: s.size.width, height: s.size.height, bearing };
      onView(lastView.current);
    }
    const sun = light.current;
    if (sun && quality !== 'low') {
      const radius = Math.max(95, Math.min(4700, Math.max(s.size.width, s.size.height) * metresPerPixel * 0.69));
      if (Math.abs(last.current.radius - radius) > radius * 0.12 || Math.hypot(ctl.target.x - last.current.shadowX, ctl.target.z - last.current.shadowZ) > radius * 0.13) {
        last.current.radius = radius; last.current.shadowX = ctl.target.x; last.current.shadowZ = ctl.target.z;
        target.position.set(ctl.target.x, 0, ctl.target.z);
        target.updateMatrixWorld();
        sun.position.set(ctl.target.x - 1650, 2700, ctl.target.z + 1300);
        Object.assign(sun.shadow.camera, { left: -radius, right: radius, top: radius, bottom: -radius, near: 50, far: 12500 });
        sun.shadow.camera.updateProjectionMatrix();
        sun.shadow.needsUpdate = true;
        gl.shadowMap.needsUpdate = true;
      }
    }
  });

  const onStart: OrbitControlsProps['onStart'] = () => { animation.current = null; };
  return <>
    <OrbitControls ref={controls} camera={camera} makeDefault minDistance={5} maxDistance={16500} minZoom={0.025} maxZoom={28}
      minPolarAngle={0.0001} maxPolarAngle={Math.PI * 0.497} enableRotate={orientation !== 'top'} zoomToCursor={true}
      enableDamping dampingFactor={0.14} onStart={onStart} />
    <primitive object={target} />
    <directionalLight ref={light} target={target} position={[-1650, 2700, 1300]} intensity={2.1} color="#fff3dc" castShadow={quality !== 'low'}
      shadow-mapSize-width={quality === 'high' ? 2048 : 1024} shadow-mapSize-height={quality === 'high' ? 2048 : 1024}
      shadow-normalBias={1.4} shadow-bias={-0.00005} shadow-radius={2} />
  </>;
}

class SceneBoundary extends Component<{ children: ReactNode; fallback: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}

function SelectionOutline({ item }: { item: Selection }) {
  const points = [...item.polygon, item.polygon[0]].map(p => toThree(p[0], p[1], item.kind === 'road' ? (p[2] ?? 0.35) + 0.18 : item.kind === 'building' ? item.base + 1.0 : item.elevation + 0.25));
  return <Line points={points} color="#1e5a48" lineWidth={2.6} depthWrite={false} renderOrder={5} toneMapped={false} />;
}

export default function Scene3D(props: Props) {
  const [detail, setDetail] = useState<Region>();
  const overview = useModel('world_overview');
  const activeDetail = useModel(detail ? modelFiles[detail] : undefined);
  const vehicleAsset = useModel(props.layers.vehicles ? 'vehicles' : undefined);
  const detailRef = useRef<Region | undefined>(undefined);

  const shareViewport = (v: Viewport) => {
    props.onViewport(v);
    const span = v.width * v.metresPerPixel;
    const limit = props.quality === 'low' ? 1250 : props.quality === 'medium' ? 3200 : 4200;
    const existing = detailRef.current;
    let next: Region | undefined;
    if (span < limit * (existing ? 1.10 : 1)) {
      const city = props.world.regions.find(region => {
        if (!region.urbanBounds) return false;
        const [a, b, c, d] = region.urbanBounds;
        return v.x > a - 65 && v.x < c + 65 && v.y > b - 100 && v.y < d + 100;
      });
      next = city?.id ?? ((props.location.id === 'panorama' && v.x > 0) ? 'CITY_MANHATTAN' : span < 1700 ? 'INTERURBAN_ZONE' : undefined);
    }
    if (next !== detailRef.current) { detailRef.current = next; setDetail(next); }
  };

  const fallback = <div className="stage-message" role="status"><strong>Vista 3D no disponible</strong><button onClick={props.onFallback}>Volver al mapa 2D</button></div>;
  const pick = (event: ThreeEvent<MouseEvent>) => {
    if (event.delta > 5) return;
    for (const intersection of event.intersections) {
      let object: Object3D | null = intersection.object;
      while (object && !object.userData.layer) object = object.parent;
      const layer = object?.userData.layer;
      const kind = ({ buildings: 'building', roads: 'road', parks: 'park', landmarks: 'landmark', terrain: 'landmark' } as const)[layer as 'buildings' | 'roads' | 'parks' | 'landmarks' | 'terrain'];
      if (kind) {
        const item = hit(props.world, intersection.point.x, -intersection.point.z, props.layers, 1.2, kind);
        if (item) { event.stopPropagation(); props.onSelect(item); return; }
      }
      // A closer solid can occlude the road or park behind it.
      if (layer !== 'vegetation') break;
    }
    event.stopPropagation();
    props.onSelect(undefined);
  };

  return <SceneBoundary fallback={fallback}>
    <div className="scene3d" aria-label="Modelo territorial interactivo" data-ready={Boolean(overview?.model)} data-vehicles-ready={Boolean(vehicleAsset?.model)}>
      <Canvas frameloop="demand" dpr={[1, dprLimits[props.quality]]} gl={{ antialias: true, logarithmicDepthBuffer: true, powerPreference: 'default', toneMapping: LinearToneMapping }}
        shadows={props.quality !== 'low'} events={filteredEvents} fallback={fallback} onCreated={({ gl }) => { gl.shadowMap.autoUpdate = false; }}
        onPointerMissed={(event) => { if (event.button === 0) props.onSelect(); }}>
        <color attach="background" args={[new Color('#dce6e0')]} />
        <hemisphereLight color="#e9f3ff" groundColor="#a8aa83" intensity={2.0} />
        <CameraRig location={props.location} orientation={props.orientation} quality={props.quality} action={props.action} onView={shareViewport} />
        <group onClick={pick}>
          {overview?.model && <ModelLayer model={overview.model} layers={props.layers} hidden={activeDetail?.model ? detail : undefined} />}
          {activeDetail?.model && <ModelLayer model={activeDetail.model} layers={props.layers} />}
        </group>
        {vehicleAsset?.model && <VehicleInstances model={vehicleAsset.model} clock={props.traffic} vehicles={props.world.traffic.vehicles} quality={props.quality} />}
        {props.selection && props.layers[featureLayer[props.selection.kind]] && <SelectionOutline item={props.selection} />}
      </Canvas>
      {overview?.error && fallback}
      {!overview && <div className="stage-message" role="status"><span className="spinner" />Cargando modelo 3D</div>}
      {overview?.model && detail && !activeDetail && <div className="detail-status" role="status"><span className="spinner" /> Cargando detalle</div>}
      {activeDetail?.error && <div className="detail-status" role="status">Vista general disponible</div>}
      {vehicleAsset?.error && <div className="detail-status traffic-error" role="status">No se pudieron cargar los vehículos</div>}
    </div>
  </SceneBoundary>;
}
