import { useEffect, useMemo, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import {
  BufferAttribute, BufferGeometry, Color, DynamicDrawUsage, Frustum, Group, InstancedMesh, Matrix4,
  MeshStandardMaterial, Object3D, Points, PointsMaterial, Sphere, Vector3,
} from 'three';
import type { Crowd, FigurePart, PedestrianView } from './pedestrians';

function partGeometry(part: FigurePart) {
  const [x,y,z] = part.pivot;
  // Flat faces match the shared Blender model. There are no textures or skeletons per instance.
  const positions = [];
  for (const face of part.faces) {
    for (let i = 1; i < face.length-1; i++) {
      for (const index of [face[0],face[i],face[i+1]]) {
        const [a,b,c] = part.vertices[index];
        positions.push(a-x,c-z,y-b);
      }
    }
  }
  const buffer = new BufferGeometry();
  buffer.setAttribute('position',new BufferAttribute(new Float32Array(positions),3));
  buffer.computeVertexNormals();
  return buffer;
}

function createFigures(crowd: Crowd) {
  const group = new Group();
  const material = new MeshStandardMaterial({ color: '#ffffff', roughness: .87 });
  const batches = crowd.rig.parts.map(part => {
    const mesh = new InstancedMesh(partGeometry(part),material,crowd.count);
    mesh.instanceMatrix.setUsage(DynamicDrawUsage);
    mesh.setColorAt(0,new Color('#ffffff'));
    mesh.instanceColor!.setUsage(DynamicDrawUsage);
    mesh.count = 0;
    mesh.frustumCulled = false;
    group.add(mesh);
    return { part,mesh };
  });
  const palette = crowd.rig.appearances.map(appearance => appearance.map(color => new Color(color)));
  const mapColors = palette.map(appearance => appearance[0].clone().multiplyScalar(.61));
  const pointGeometry = new BufferGeometry();
  const positions = new BufferAttribute(new Float32Array(crowd.count*3),3).setUsage(DynamicDrawUsage);
  const colors = new BufferAttribute(new Float32Array(crowd.count*3),3).setUsage(DynamicDrawUsage);
  pointGeometry.setAttribute('position',positions);
  pointGeometry.setAttribute('color',colors);
  pointGeometry.setDrawRange(0,0);
  const dotMaterial = new PointsMaterial({ size: 1.40, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: .78, depthWrite: false });
  const dots = new Points(pointGeometry,dotMaterial);
  dots.frustumCulled = false;
  group.add(dots);
  return { group,material,batches,palette,mapColors,positions,colors,pointGeometry,dotMaterial };
}

export default function Pedestrians3D({ crowd,clock,playing }: PedestrianView) {
  const invalidate = useThree(state => state.invalidate);
  const display = useMemo(() => createFigures(crowd),[crowd]);
  const tools = useMemo(() => ({
    frustum: new Frustum(), visibility: new Sphere(new Vector3(),1.32), matrix: new Matrix4(),
    root: new Object3D(), limb: new Object3D(), withColor: new Int16Array(crowd.count).fill(-1),
  }),[crowd]);
  const request = useRef<number | undefined>(undefined);

  useEffect(() => {
    invalidate();
    return () => {
      window.clearTimeout(request.current);
      request.current = undefined;
    };
  },[playing,display,invalidate]);

  useEffect(() => () => {
    for (const { mesh } of display.batches) {
      mesh.geometry.dispose();
      mesh.dispose();
    }
    display.material.dispose();
    display.dotMaterial.dispose();
    display.pointGeometry.dispose();
  },[display]);

  useFrame(({ camera,size }) => {
    const { frustum,visibility,matrix,root,limb,withColor } = tools;
    camera.updateMatrixWorld();
    frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse));
    const near = size.height * camera.projectionMatrix.elements[5] * 1.72 / 10;
    let details = 0, distant = 0, version = false;
    const { rig } = crowd;
    crowd.each(clock.at(performance.now()),p => {
      visibility.center.set(p.x,p.z+.86,-p.y);
      if (!frustum.intersectsSphere(visibility)) return;
      if (camera.position.distanceToSquared(visibility.center) > near*near) {
        const c = display.mapColors[p.appearance];
        display.positions.setXYZ(distant,p.x,p.z+1.02,-p.y);
        display.colors.setXYZ(distant,c.r,c.g,c.b);
        distant++;
        return;
      }
      const index = details++;
      const stride = Math.sin(p.stride);
      const bob = -rig.hip*(1-Math.cos(.47*stride));
      root.position.set(p.x,p.z+bob*p.scale,-p.y);
      root.rotation.y = p.heading;
      root.scale.setScalar(p.scale);
      root.updateMatrix();
      const recolor = withColor[index] !== p.appearance;
      const palette = display.palette[p.appearance];
      for (const { part,mesh } of display.batches) {
        const [x,y,z] = part.pivot;
        const lift = part.name.startsWith('Pierna') || part.name.startsWith('Zapato')
          ? rig.lift*Math.max(0,Math.sign(part.swing)*stride) : 0;
        limb.position.set(x,z+lift,-y);
        limb.rotation.z = -part.swing*stride;
        limb.updateMatrix();
        mesh.setMatrixAt(index,matrix.multiplyMatrices(root.matrix,limb.matrix));
        if (recolor) mesh.setColorAt(index,palette[part.color]);
      }
      version ||= recolor;
      withColor[index] = p.appearance;
    });

    for (const { mesh } of display.batches) {
      mesh.count = details;
      if (!details) continue;
      mesh.instanceMatrix.clearUpdateRanges();
      mesh.instanceMatrix.addUpdateRange(0,details*16);
      mesh.instanceMatrix.needsUpdate = true;
      if (version) mesh.instanceColor!.needsUpdate = true;
    }
    display.pointGeometry.setDrawRange(0,distant);
    if (distant) {
      for (const attribute of [display.positions,display.colors]) {
        attribute.clearUpdateRanges();
        attribute.addUpdateRange(0,distant*3);
        attribute.needsUpdate = true;
      }
    }
    if (playing && details + distant > 0 && request.current === undefined) {
      request.current = window.setTimeout(() => {
        request.current = undefined;
        if (clock.playing) invalidate();
      },details ? 32 : 155);
    }
  });
  return <primitive object={display.group} dispose={null} />;
}
