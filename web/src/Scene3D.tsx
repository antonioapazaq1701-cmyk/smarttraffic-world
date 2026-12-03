import { Component, useEffect, useLayoutEffect, useMemo, useRef, useState, type ComponentRef, type ReactNode } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { Box3, Material, Mesh, Object3D, PerspectiveCamera, Raycaster, Texture, Vector2, Vector3, type BufferGeometry } from 'three';
import { asset, type ViewAction } from './data';
import Pedestrians3D from './Pedestrians3D';
import type { PedestrianView } from './pedestrians';

function dispose(scene: Object3D) {
  const materials = new Set<Material>(), textures = new Set<Texture>(), geometries = new Set<BufferGeometry>();
  scene.traverse(object => {
    if (!(object instanceof Mesh)) return;
    geometries.add(object.geometry);
    for (const material of Array.isArray(object.material) ? object.material : [object.material]) materials.add(material);
  });
  for (const material of materials) {
    for (const value of Object.values(material)) if (value instanceof Texture) textures.add(value);
    material.dispose();
  }
  for (const texture of textures) {
    texture.dispose();
    if (texture.image instanceof ImageBitmap) texture.image.close();
  }
  for (const geometry of geometries) geometry.dispose();
}

function Model({ scene, action, groundZoom }: { scene: Object3D; action?: ViewAction; groundZoom: boolean }) {
  const { camera, gl, size, invalidate } = useThree();
  const controls = useRef<ComponentRef<typeof OrbitControls>>(null);
  const home = useRef<{ center: Vector3; offset: Vector3 } | null>(null);
  const focusGround = useMemo(() => {
    if (!groundZoom) return;
    const terrain: Mesh[] = [];
    scene.traverse(node => {
      if (node.userData.layer !== 'terrain') return;
      node.traverse(part => { if (part instanceof Mesh) terrain.push(part); });
    });
    const ray = new Raycaster();
    const center = new Vector2();
    return (target: Vector3) => {
      // Use the visible ground along the center ray as the zoom pivot.
      // The camera keeps its current position and orientation.
      camera.updateMatrixWorld();
      ray.setFromCamera(center,camera);
      const ground = ray.intersectObjects(terrain,false)[0];
      if (ground) target.copy(ground.point);
    };
  }, [camera,groundZoom,scene]);

  useLayoutEffect(() => {
    if (!(camera instanceof PerspectiveCamera) || !controls.current) return;
    const box = new Box3().setFromObject(scene);
    const center = box.getCenter(new Vector3());
    const forward = new Vector3(.31,-.95,-.69).normalize();
    const right = new Vector3().crossVectors(forward,camera.up).normalize();
    const up = new Vector3().crossVectors(right,forward);
    const tangent = Math.tan(camera.fov*Math.PI/360);
    let distance = 0;
    for (const x of [box.min.x,box.max.x]) for (const y of [box.min.y,box.max.y]) for (const z of [box.min.z,box.max.z]) {
      const corner = new Vector3(x,y,z).sub(center);
      const projected = Math.max(Math.abs(corner.dot(right))/(tangent*camera.aspect), Math.abs(corner.dot(up))/tangent);
      distance = Math.max(distance,projected*1.12-corner.dot(forward));
    }
    const offset = forward.multiplyScalar(-distance);
    const firstFit = home.current === null;
    home.current = { center, offset };
    if (firstFit) camera.position.copy(center).add(offset);
    camera.near = .06;
    camera.far = Math.max(5000, box.getSize(new Vector3()).length()*16);
    camera.updateProjectionMatrix();
    if (firstFit) controls.current.target.copy(center);
    controls.current.update();
    invalidate();
  }, [camera, scene, size.width, size.height, invalidate]);

  useEffect(() => {
    const orbit = controls.current;
    const homeView = home.current;
    if (!action || !orbit || !homeView) return;
    if (action.type === 'reset') {
      orbit.target.copy(homeView.center);
      camera.position.copy(homeView.center).add(homeView.offset);
    } else if (action.type === 'zoom-in' || action.type === 'zoom-out') {
      focusGround?.(orbit.target);
      const radius = camera.position.clone().sub(orbit.target).multiplyScalar(action.type === 'zoom-in' ? .73 : 1.37);
      if (radius.length() > .07) camera.position.copy(orbit.target).add(radius);
    }
    orbit.update();
    invalidate();
  }, [action, camera, focusGround, invalidate]);

  useEffect(() => {
    const canvas = gl.domElement, orbit = controls.current;
    canvas.tabIndex = 0;
    canvas.setAttribute('aria-label','Explorar escena 3D');
    orbit?.listenToKeyEvents(canvas);
    const rebaseZoom = () => { if (orbit) focusGround?.(orbit.target); };
    const focus = (event: PointerEvent) => {
      canvas.focus({ preventScroll: true });
      if (event.pointerType === 'touch' && !event.isPrimary) rebaseZoom();
    };
    canvas.addEventListener('pointerdown',focus);
    if (focusGround) canvas.addEventListener('wheel',rebaseZoom,true);
    return () => {
      orbit?.stopListenToKeyEvents();
      canvas.removeEventListener('pointerdown',focus);
      canvas.removeEventListener('wheel',rebaseZoom,true);
    };
  }, [gl,focusGround]);

  return <>
    <primitive object={scene} dispose={null} />
    <OrbitControls ref={controls} makeDefault enableDamping zoomToCursor />
  </>;
}

class SceneBoundary extends Component<{ children: ReactNode; fallback: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? this.props.fallback : this.props.children; }
}

export default function Scene3D({ model, action, pedestrians }: { model: string; action?: ViewAction; pedestrians?: PedestrianView }) {
  const [state, setState] = useState<{ scene?: Object3D; error?: boolean }>({});
  useEffect(() => {
    let active = true;
    let owned: Object3D | undefined;
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    loader.loadAsync(asset(`models/${model}.glb`)).then(result => {
      if (!active) return dispose(result.scene);
      owned = result.scene;
      setState({ scene: owned });
    }).catch(() => { if (active) setState({ error: true }); });
    return () => { active = false; if (owned) dispose(owned); };
  }, [model]);
  const failed = <div className="stage-message" role="alert">No se pudo abrir el modelo 3D.</div>;
  return <div className="scene3d" data-ready={Boolean(state.scene)}>
    <SceneBoundary fallback={failed}>
      {state.scene && <Canvas frameloop="demand" dpr={[1,1.45]}
        camera={{ fov: 43 }} gl={{ antialias: true, logarithmicDepthBuffer: true }} fallback={failed}>
        <color attach="background" args={['#dce6de']} />
        <hemisphereLight color="#f4f9ff" groundColor="#a1a185" intensity={2.1} />
        <directionalLight color="#fff3df" position={[-600,1400,750]} intensity={2.35} />
        <Model scene={state.scene} action={action} groundZoom={model === 'world'} />
        {pedestrians && <Pedestrians3D {...pedestrians} />}
      </Canvas>}
    </SceneBoundary>
    {state.error ? failed : !state.scene && <div className="stage-message" role="status">Cargando modelo 3D…</div>}
  </div>;
}
