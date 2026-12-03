import { useEffect, useLayoutEffect, useRef } from 'react';
import { fitScale, type World, type MapFrame, type Layers, type ViewAction, type Viewport, type Point, type XY } from './data';
import type { PedestrianView } from './pedestrians';

type Camera = { x: number; y: number; scale: number };
type Props = { world: World; frame: MapFrame; layers: Layers; action?: ViewAction;
  onViewport: (viewport: Viewport) => void; pedestrians?: PedestrianView };

function trace(ctx: CanvasRenderingContext2D, p: Point[], close = true) {
  if (!p.length) return;
  ctx.moveTo(p[0][0], p[0][1]);
  for (const [x, y] of p.slice(1)) ctx.lineTo(x, y);
  if (close) ctx.closePath();
}

function fill(ctx: CanvasRenderingContext2D, points: Point[], color: string) {
  ctx.beginPath();
  trace(ctx, points);
  ctx.fillStyle = color;
  ctx.fill();
}

function makeTerrain(world: World) {
  const [x0, y0, x1, y1] = world.metadata.bounds;
  const tile = document.createElement('canvas');
  tile.width = 2400;
  tile.height = Math.round(tile.width * (y1 - y0) / (x1 - x0));
  const ctx = tile.getContext('2d')!;
  ctx.setTransform(tile.width / (x1 - x0), 0, 0, -tile.height / (y1 - y0), -x0 * tile.width / (x1 - x0), y1 * tile.height / (y1 - y0));
  fill(ctx, world.metadata.outline, '#b8c5a0');
  for (let i = 0; i < world.landscape.palette.length; i++) {
    ctx.beginPath();
    const vertices = world.landscape.terrainVertices;
    for (const [tone, a, b, c] of world.landscape.terrain) {
      if (tone !== i) continue;
      ctx.moveTo(vertices[a][0], vertices[a][1]);
      ctx.lineTo(vertices[b][0], vertices[b][1]);
      ctx.lineTo(vertices[c][0], vertices[c][1]);
      ctx.closePath();
    }
    ctx.fillStyle = world.landscape.palette[i];
    ctx.fill();
  }
  return tile;
}

function paint(ctx: CanvasRenderingContext2D, world: World, camera: Camera, width: number, height: number, terrain: HTMLCanvasElement,
  layers: Layers, dpr: number) {
  const { x, y, scale } = camera;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = '#e4eae0';
  ctx.fillRect(0, 0, width, height);
  ctx.translate(width / 2 - x * scale, height / 2 + y * scale);
  ctx.scale(scale, -scale);
  const x0 = x - width / (scale * 2), y0 = y - height / (scale * 2), x1 = x + width / (scale * 2), y1 = y + height / (scale * 2);
  const grid = scale < 0.24 ? 500 : scale < 1.1 ? 200 : 50;
  ctx.beginPath();
  for (let i = Math.floor(x0 / grid) * grid; i < x1; i += grid) { ctx.moveTo(i, y0); ctx.lineTo(i, y1); }
  for (let j = Math.floor(y0 / grid) * grid; j < y1; j += grid) { ctx.moveTo(x0, j); ctx.lineTo(x1, j); }
  ctx.lineWidth = 1 / scale;
  ctx.strokeStyle = '#63806e23';
  ctx.stroke();
  const [wx0, wy0, wx1, wy1] = world.metadata.bounds;
  if (layers.terrain) {
    ctx.save();
    ctx.scale(1, -1);
    ctx.drawImage(terrain, wx0, -wy1, wx1 - wx0, wy1 - wy0);
    ctx.restore();
    for (const f of world.landscape.features) if (f.layer === 'trails') fill(ctx, f.polygon, '#e1d2ac');
  }
  if (layers.landmarks) for (const f of [...world.landmarks].reverse()) {
    if (f.featureType === 'lake') {
      fill(ctx, f.polygon, '#75a2b4');
      ctx.lineWidth = 1 / scale;
      ctx.strokeStyle = '#466f81';
      ctx.stroke();
    }
    if (f.featureType === 'lake' && scale > .25) {
      f.shoreBands?.forEach((band, i) => fill(ctx, band, i ? '#78a3aa' : '#8caeac'));
    }
    if (f.featureType === 'island') {
      fill(ctx, f.polygon, '#c5b791');
      const [cx,cy] = f.center!;
      fill(ctx, f.polygon.map(([a,b]) => [cx+(a-cx)*.87,cy+(b-cy)*.87]), '#91a179');
    }
    if (f.featureType === 'river') fill(ctx, f.polygon, '#6695ab');
  }
  if (layers.sidewalks) {
    for (const region of world.regions) {
      if (!region.urbanBounds) continue;
      const [a, b, c, d] = region.urbanBounds;
      if (region.urbanPolygon) fill(ctx, region.urbanPolygon, '#dfd0b0');
      else {
        ctx.fillStyle = region.id === 'CITY_BARCELONA' ? '#e1d7bc' : '#d2d9cd';
        ctx.fillRect(a, b, c - a, d - b);
      }
    }
    ctx.beginPath();
    for (const block of world.blocks) trace(ctx, block.polygon);
    ctx.fillStyle = '#eee7d5';
    ctx.fill();
  }
  if (layers.parks) {
    for (const park of world.parks) {
      fill(ctx, park.polygon, park.type === 'plaza' ? '#e5d5b2' : '#90ad76');
      for (const path of park.paths) {
        ctx.beginPath();
        trace(ctx, path.geometry, false);
        ctx.lineWidth = path.width;
        ctx.strokeStyle = '#e4d9b9';
        ctx.stroke();
      }
      if (park.water.length) fill(ctx, park.water, '#6b9aa0');
    }
  }
  if (layers.buildings) {
    for (const b of world.buildings) {
      if (!b.polygon.some(p => p[0] > x0 - 90 && p[0] < x1 + 90 && p[1] > y0 - 90 && p[1] < y1 + 90)) continue;
      fill(ctx, b.polygon, b.color);
      if (scale > 0.43) {
        ctx.lineWidth = 0.58 / scale;
        ctx.strokeStyle = '#32433852';
        ctx.stroke();
      }
    }
  }
  if (layers.vegetation) {
    const colors = ['#5b805b', '#719461', '#507b5b', '#668a62'];
    for (let v = 0; v < colors.length; v++) {
      ctx.beginPath();
      for (const [, tx, ty, , size, variant] of world.landscape.trees) {
        if (variant !== v || tx < x0 - 10 || tx > x1 + 10 || ty < y0 - 10 || ty > y1 + 10) continue;
        const radius = Math.max(2.4 * size, 0.58 / scale);
        ctx.moveTo(tx + radius, ty);
        ctx.arc(tx, ty, radius, 0, Math.PI * 2);
      }
      ctx.fillStyle = colors[v];
      ctx.fill();
    }
  }
  if (layers.roads) {
    const palette = { trails: '#e1d2ac', shoulders: '#8d9282', median: '#91a56f', connections: '#46585a' };
    for (const f of world.landscape.features) if (f.layer !== 'trails') fill(ctx, f.polygon, palette[f.layer]);
    for (const type of ['street', 'avenue', 'roundabout', 'highway', 'connector']) {
      ctx.beginPath();
      for (const r of world.network.edges) if (r.type === type) trace(ctx, r.polygon);
      ctx.fillStyle = type === 'street' ? '#a8aaa0' : type === 'avenue' || type === 'roundabout' ? '#909890' : '#45585a';
      ctx.fill();
    }
  }
  if (layers.landmarks) for (const f of [...world.landmarks].reverse()) {
    if (f.featureType === 'stadium' && f.center && f.dimensions) {
      const [x, y] = f.center, [rx, ry] = f.dimensions;
      fill(ctx, f.polygon, f.style === 'camp' ? '#9a7267' : '#83949b');
      ctx.save();
      ctx.translate(x,y); ctx.rotate(f.heading ?? 0);
      ctx.fillStyle = '#52697b';
      ctx.beginPath();
      ctx.ellipse(0, 0, rx * .73, ry * .70, 0, 0, 2 * Math.PI);
      ctx.fill();
      ctx.fillStyle = '#82ac70';
      ctx.fillRect(-rx * .46, -ry * .40, rx * .92, ry * .80);
      ctx.strokeStyle = '#d4e2c5'; ctx.lineWidth = .5;
      ctx.strokeRect(-rx*.46,-ry*.4,rx*.92,ry*.8);
      ctx.restore();
    } else if (f.structures) {
      fill(ctx, f.polygon, '#bcc7a3');
      for (const wing of f.structures) {
        fill(ctx, wing.polygon, wing.role === 'court' ? '#be8966' : f.featureType === 'hospital' ? '#86aba6' : '#b48d73');
        ctx.strokeStyle = '#716c5d'; ctx.lineWidth = .65; ctx.stroke();
      }
    } else if (f.featureType === 'tunnel') {
      ctx.beginPath();
      trace(ctx, f.polygon);
      ctx.lineWidth = Math.max(1.1 / scale, 1.0);
      ctx.setLineDash([5 / scale, 3 / scale]);
      ctx.strokeStyle = '#dde0d2';
      ctx.stroke();
      ctx.setLineDash([]);
    } else if (f.featureType === 'islands') {
      for (const [x, y, rx, ry] of f.islands ?? []) {
        ctx.beginPath();
        ctx.ellipse(x, y, rx, ry, 0, 0, 2 * Math.PI);
        ctx.fillStyle = '#b79758';
        ctx.fill();
      }
      for (const path of f.walkways ?? []) {
        ctx.beginPath(); trace(ctx,path,false); ctx.strokeStyle='#a68556'; ctx.lineWidth=1.6; ctx.stroke();
      }
    } else if (f.featureType === 'pier') {
      fill(ctx, f.polygon, '#98714e');
      for (const path of f.fingers ?? []) {
        ctx.beginPath(); trace(ctx,path,false); ctx.strokeStyle='#98714e'; ctx.lineWidth=3.4; ctx.stroke();
      }
    }
    else if (f.featureType === 'lookout') fill(ctx, f.polygon, '#97a66d');
    else if (f.featureType === 'bridge' && layers.roads) {
      ctx.beginPath(); trace(ctx, f.polygon); ctx.lineWidth = Math.max(0.9 / scale, 1); ctx.strokeStyle = '#d9c7ab'; ctx.stroke();
    }
    for (const path of f.paths ?? []) {
      ctx.beginPath(); trace(ctx,path,false); ctx.lineWidth=f.featureType === 'stadium' ? 7 : 3;
      ctx.strokeStyle='#d7c5a4'; ctx.stroke();
    }
  }
  ctx.lineWidth = 1 / scale;
  ctx.strokeStyle = '#6d836d8c';
  ctx.beginPath();
  trace(ctx, world.metadata.outline);
  ctx.stroke();
  ctx.scale(1, -1);
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';
  const label = (text: string, px: number, py: number, size: number, color: string) => {
    ctx.font = `650 ${size / scale}px "Segoe UI", system-ui, sans-serif`;
    ctx.lineWidth = 3.2 / scale;
    ctx.strokeStyle = '#f4f6e8df';
    ctx.strokeText(text, px, -py);
    ctx.fillStyle = color;
    ctx.fillText(text, px, -py);
  };
  if (scale < 0.7) {
    const mid = (world.metadata.dimensions.length + world.metadata.dimensions.urbanGap) / 4 - 40;
    if (scale > 0.035) {
      label('Barcelona', -mid, world.metadata.dimensions.northernWidth * 0.445, 15, '#263d35');
      label('Manhattan', mid, world.metadata.dimensions.northernWidth * 0.445, 15, '#263d35');
      label('Madrid', 0, world.metadata.bounds[1] + 160, 15, '#263d35');
    }
    if (scale > 0.105 && scale < 0.4) label('Corredor interurbano', -400, 275, 12, '#455b45');
  }
  if (scale > 0.20 && scale < 2.6 && layers.parks) {
    for (const park of world.metadata.labels.filter(p => p.kind === 'central' || p.kind === 'retreat')) {
      label(park.name, park.center[0], park.center[1], 12, '#3f5c3f');
    }
  }
  if (layers.landmarks && scale > .9) {
    for (const f of world.landmarks) if (f.center && ['hospital','school','sports','library'].includes(f.featureType)) {
      label(f.name, f.center[0], f.center[1], 11, '#3f5146');
    }
  }
  if (layers.landmarks && scale > 0.068 && scale < 3.1) {
    const shown = new Set(scale > .27 ? ['lake','lookout','stadium','islands','bridge','university','island'] : ['lake']);
    for (const place of world.metadata.labels.filter(p => shown.has(p.kind))) {
      label(place.name, place.center[0], place.center[1] + (place.kind === 'lake' ? 125 : 26), place.kind === 'lake' ? 14 : 12, '#294d58');
    }
  }
}

function drawPedestrians(ctx: CanvasRenderingContext2D, camera: Camera, width: number, height: number, now: number, view?: PedestrianView) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.clearRect(0,0,width,height);
  if (!view || !camera.scale) return;
  const { x,y,scale } = camera;
  const close = scale > 1.65;
  const radius = close ? Math.max(1.6,.27*scale) : scale > .45 ? 1.13 : .77;
  ctx.globalAlpha = close ? 1 : .83;
  view.crowd.each(view.clock.at(now),p => {
    const px = width/2 + (p.x-x)*scale, py = height/2 - (p.y-y)*scale;
    if (px < -9 || px > width+9 || py < -9 || py > height+9) return;
    const [coat,,skin] = view.crowd.rig.appearances[p.appearance];
    if (close) {
      ctx.beginPath();
      ctx.ellipse(px,py,radius*.75,radius*1.18,-p.heading,0,Math.PI*2);
      ctx.fillStyle = coat;
      ctx.fill();
      ctx.strokeStyle = '#354036';
      ctx.lineWidth = .65;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(px+Math.cos(p.heading)*radius*.26,py-Math.sin(p.heading)*radius*.26,radius*.54,0,Math.PI*2);
      ctx.fillStyle = skin;
      ctx.fill();
    } else {
      ctx.fillStyle = scale > .45 ? coat : '#526552';
      ctx.fillRect(px-radius,py-radius,radius*2,radius*2);
    }
  });
  ctx.globalAlpha = 1;
}

export default function Map2D(props: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const overlay = useRef<HTMLCanvasElement>(null);
  const redrawPeople = useRef<() => void>(() => {});
  const camera = useRef<Camera>({ x: props.frame.target[0], y: props.frame.target[1], scale: 0 });
  const latest = useRef(props);
  latest.current = props;
  const draw = useRef<() => void>(() => {});
  const animate = useRef<(next: Camera, instant?: boolean) => void>(() => {});
  const size = useRef({ width: 1, height: 1 });
  const animation = useRef(0);
  const pointers = useRef(new Map<number, XY>());
  const drag = useRef({ x: 0, y: 0, moved: false });

  useLayoutEffect(() => {
    const el = canvas.current!;
    const ctx = el.getContext('2d', { alpha: false })!;
    const terrain = makeTerrain(props.world);
    const peopleCanvas = overlay.current!;
    const peopleCtx = peopleCanvas.getContext('2d')!;
    let frame = 0, peopleFrame = 0;
    let lastPeopleFrame = -Infinity;
    const paintPeople = (time: number, force = false) => {
      const { pedestrians } = latest.current;
      if (force || time-lastPeopleFrame >= 35) {
        drawPedestrians(peopleCtx,camera.current,size.current.width,size.current.height,time,pedestrians);
        lastPeopleFrame = time;
      }
      if (pedestrians?.playing && !peopleFrame) peopleFrame = requestAnimationFrame(tickPeople);
    };
    function tickPeople(time: number) {
      peopleFrame = 0;
      paintPeople(time);
    }
    redrawPeople.current = () => {
      cancelAnimationFrame(peopleFrame);
      peopleFrame = 0;
      paintPeople(performance.now(),true);
    };
    let lastUpdate = 0;
    const paintFrame = (time: number) => {
      frame = 0;
      const { width, height } = size.current;
      if (camera.current.scale <= 0) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      paint(ctx, latest.current.world, camera.current, width, height, terrain, latest.current.layers, dpr);
      paintPeople(time,true);
      if (time - lastUpdate > 35 || !animation.current) {
        lastUpdate = time;
        latest.current.onViewport({ x: camera.current.x, y: camera.current.y, metresPerPixel: 1 / camera.current.scale, width, height, bearing: 0 });
      }
    };
    draw.current = () => { if (!frame) frame = requestAnimationFrame(paintFrame); };
    const observer = new ResizeObserver(() => {
      const { width, height } = el.getBoundingClientRect();
      if (!width || !height) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      size.current = { width, height };
      el.width = Math.round(width * dpr);
      el.height = Math.round(height * dpr);
      peopleCanvas.width = el.width;
      peopleCanvas.height = el.height;
      if (!camera.current.scale) camera.current.scale = fitScale(latest.current.frame, width, height);
      draw.current();
    });
    observer.observe(el);
    animate.current = (next, instant) => {
      cancelAnimationFrame(animation.current);
      if (instant || !camera.current.scale || matchMedia('(prefers-reduced-motion: reduce)').matches) {
        animation.current = 0;
        camera.current = next;
        draw.current();
        return;
      }
      const time = performance.now(), from = camera.current;
      const update = (now: number) => {
        const t = Math.min(1, (now - time) / 420), eased = t * t * (3 - 2 * t);
        camera.current = { x: from.x + (next.x - from.x) * eased, y: from.y + (next.y - from.y) * eased,
          scale: from.scale * Math.pow(next.scale / from.scale, eased) };
        animation.current = t < 1 ? requestAnimationFrame(update) : 0;
        draw.current();
      };
      animation.current = requestAnimationFrame(update);
    };
    const wheel = (event: WheelEvent) => {
      event.preventDefault();
      const bounds = el.getBoundingClientRect();
      zoom(Math.exp(-event.deltaY * (event.deltaMode === 1 ? 0.038 : 0.0016)), event.clientX - bounds.left, event.clientY - bounds.top);
    };
    el.addEventListener('wheel', wheel, { passive: false });
    return () => { observer.disconnect(); el.removeEventListener('wheel', wheel); cancelAnimationFrame(frame); cancelAnimationFrame(peopleFrame); cancelAnimationFrame(animation.current); };
  }, [props.world]);

  function zoom(factor: number, px: number, py: number) {
    cancelAnimationFrame(animation.current);
    animation.current = 0;
    const { x, y, scale } = camera.current;
    const { width, height } = size.current;
    const next = Math.max(0.022, Math.min(14, scale * factor));
    camera.current = { x: x + (px - width / 2) * (1 / scale - 1 / next), y: y - (py - height / 2) * (1 / scale - 1 / next), scale: next };
    draw.current();
  }

  useEffect(() => {
    if (!camera.current.scale) return;
    const { width, height } = size.current;
    animate.current({ x: props.frame.target[0], y: props.frame.target[1], scale: fitScale(props.frame, width, height) });
  }, [props.frame]);

  useEffect(() => { draw.current(); }, [props.layers]);
  const crowd = props.pedestrians?.crowd;
  const playing = props.pedestrians?.playing;
  useEffect(() => { redrawPeople.current(); }, [crowd, playing]);
  useEffect(() => {
    const action = props.action;
    if (!action || camera.current.scale <= 0) return;
    const { width, height } = size.current;
    switch (action.type) {
      case 'zoom-in': case 'zoom-out': zoom(action.type === 'zoom-in' ? 1.42 : 1 / 1.42, width / 2, height / 2); break;
      case 'reset': animate.current({ x: latest.current.frame.target[0], y: latest.current.frame.target[1], scale: fitScale(latest.current.frame, width, height) }); break;
    }
  }, [props.action]);

  return <><canvas ref={canvas} aria-label="Mapa catastral interactivo" tabIndex={0} onPointerDown={event => {
    if (event.button !== 0) return;
    const el = event.currentTarget;
    el.setPointerCapture(event.pointerId);
    pointers.current.set(event.pointerId, [event.clientX, event.clientY]);
    if (pointers.current.size === 1) drag.current = { x: event.clientX, y: event.clientY, moved: false };
    else drag.current.moved = true;
    cancelAnimationFrame(animation.current);
    animation.current = 0;
  }} onPointerMove={event => {
    const from = pointers.current.get(event.pointerId);
    if (!from) return;
    const to: XY = [event.clientX, event.clientY];
    pointers.current.set(event.pointerId, to);
    const others = [...pointers.current].find(([id]) => id !== event.pointerId)?.[1];
    if (others) {
      const bounds = event.currentTarget.getBoundingClientRect();
      const prev = Math.hypot(from[0] - others[0], from[1] - others[1]);
      if (prev > 2) zoom(Math.hypot(to[0] - others[0], to[1] - others[1]) / prev, (to[0] + others[0]) / 2 - bounds.left, (to[1] + others[1]) / 2 - bounds.top);
    }
    const dx = to[0] - from[0], dy = to[1] - from[1];
    const hysteresis = Math.hypot(to[0] - drag.current.x, to[1] - drag.current.y);
    if (hysteresis > 4) drag.current.moved = true;
    if (drag.current.moved) {
      camera.current.x -= dx / camera.current.scale;
      camera.current.y += dy / camera.current.scale;
      draw.current();
    }
  }} onPointerUp={event => { pointers.current.delete(event.pointerId); }} onPointerCancel={event => { pointers.current.delete(event.pointerId); }} onKeyDown={event => {
    const { x, y, scale } = camera.current;
    const { width, height } = size.current;
    const shift = (event.shiftKey ? 135 : 60) / scale;
    const delta: Record<string, XY> = { ArrowLeft: [-shift, 0], ArrowRight: [shift, 0], ArrowUp: [0, shift], ArrowDown: [0, -shift] };
    if (delta[event.key]) {
      event.preventDefault();
      animate.current({ x: x + delta[event.key][0], y: y + delta[event.key][1], scale }, true);
    } else if (['+', '=', '-'].includes(event.key)) {
      event.preventDefault();
      zoom(event.key === '-' ? 0.74 : 1.35, width / 2, height / 2);
    }
  }} /><canvas ref={overlay} className="walkers-2d" aria-hidden="true" /></>;
}
