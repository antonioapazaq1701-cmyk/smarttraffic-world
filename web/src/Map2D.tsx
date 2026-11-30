import { useEffect, useLayoutEffect, useRef } from 'react';
import { fitScale, hit, featureLayer, type World, type Location, type Layers, type Selection, type ViewAction, type Viewport, type Point, type XY } from './data';
import type { TrafficClock } from './traffic';

type Camera = { x: number; y: number; scale: number };
type Props = { world: World; location: Location; layers: Layers; selection?: Selection; action?: ViewAction; traffic: TrafficClock;
  onSelect: (item?: Selection) => void; onViewport: (viewport: Viewport) => void };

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
  layers: Layers, selected: Selection | undefined, dpr: number) {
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
    else if (f.featureType === 'boat') fill(ctx, f.polygon, '#f4e5b8');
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
  if (selected && layers[featureLayer[selected.kind]]) {
    fill(ctx, selected.polygon, '#efffc956');
    ctx.lineWidth = 2.2 / scale;
    ctx.strokeStyle = '#245344';
    ctx.stroke();
  }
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
    for (const park of world.metadata.locations.filter(p => p.id === 'central-park' || p.id === 'retiro')) {
      label(park.name, park.target[0], park.target[1], 12, '#3f5c3f');
    }
  }
  if (layers.landmarks && scale > .9) {
    for (const f of world.landmarks) if (f.center && ['hospital','school','sports','library'].includes(f.featureType)) {
      label(f.name, f.center[0], f.center[1], 11, '#3f5146');
    }
  }
  if (layers.landmarks && scale > 0.068 && scale < 3.1) {
    const shown = new Set(scale > .27 ? ['lake','lookout','camp','bernabeu','islands','bridge','university','island'] : ['lake']);
    for (const place of world.metadata.locations.filter(p => shown.has(p.id))) {
      label(place.name, place.target[0], place.target[1] + (place.id === 'lake' ? 125 : 26), place.id === 'lake' ? 14 : 12, '#294d58');
    }
  }
}

export default function Map2D(props: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const overlay = useRef<HTMLCanvasElement>(null);
  const camera = useRef<Camera>({ x: props.location.target[0], y: props.location.target[1], scale: 0 });
  const latest = useRef(props);
  latest.current = props;
  const draw = useRef<() => void>(() => {});
  const drawFleet = useRef<() => void>(() => {});
  const animate = useRef<(next: Camera, instant?: boolean) => void>(() => {});
  const size = useRef({ width: 1, height: 1 });
  const animation = useRef(0);
  const pointers = useRef(new Map<number, XY>());
  const drag = useRef({ x: 0, y: 0, moved: false });

  useLayoutEffect(() => {
    const el = canvas.current!;
    const ctx = el.getContext('2d', { alpha: false })!;
    const moving = overlay.current!;
    const moveCtx = moving.getContext('2d')!;
    const terrain = makeTerrain(props.world);
    let frame = 0;
    let trafficFrame = 0;
    let lastUpdate = 0;
    const paintFleet = (time: number) => {
      trafficFrame = 0;
      const { width, height } = size.current;
      const { x, y, scale } = camera.current;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      moveCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
      moveCtx.clearRect(0, 0, width, height);
      if (latest.current.layers.vehicles && scale > 0) {
        latest.current.traffic.each(time, (vehicle, model, [vx, vy, , heading]) => {
          const px = width / 2 + (vx - x) * scale, py = height / 2 - (vy - y) * scale;
          if (px < -25 || px > width + 25 || py < -25 || py > height + 25) return;
          const length = Math.max(scale > 1 ? 4.2 : 3.1, model.length * scale);
          const breadth = Math.max(scale > 1 ? 2.4 : 1.65, model.width * scale);
          moveCtx.save();
          moveCtx.translate(px, py);
          moveCtx.rotate(-heading);
          moveCtx.beginPath();
          moveCtx.roundRect(-length / 2, -breadth / 2, length, breadth, Math.min(breadth * 0.24, 1.3));
          moveCtx.fillStyle = vehicle.color;
          moveCtx.fill();
          moveCtx.strokeStyle = '#263b37c9';
          moveCtx.lineWidth = scale > 1 ? .75 : .55;
          moveCtx.stroke();
          if (length > 6) {
            moveCtx.fillStyle = '#405963';
            moveCtx.fillRect(length * .13, -breadth * .38, Math.max(1, length * .14), breadth * .76);
          }
          moveCtx.restore();
        });
        if (latest.current.traffic.playing) drawFleet.current();
      }
    };
    drawFleet.current = () => { if (!trafficFrame) trafficFrame = requestAnimationFrame(paintFleet); };
    const unsubscribe = props.traffic.subscribe(drawFleet.current);
    const paintFrame = (time: number) => {
      frame = 0;
      const { width, height } = size.current;
      if (camera.current.scale <= 0) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      paint(ctx, latest.current.world, camera.current, width, height, terrain, latest.current.layers, latest.current.selection, dpr);
      drawFleet.current();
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
      moving.width = el.width;
      moving.height = el.height;
      if (!camera.current.scale) camera.current.scale = fitScale(latest.current.location, width, height);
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
    return () => { unsubscribe(); observer.disconnect(); el.removeEventListener('wheel', wheel); cancelAnimationFrame(frame); cancelAnimationFrame(trafficFrame); cancelAnimationFrame(animation.current); };
  }, [props.world, props.traffic]);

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
    animate.current({ x: props.location.target[0], y: props.location.target[1], scale: fitScale(props.location, width, height) });
  }, [props.location]);

  useEffect(() => { draw.current(); }, [props.layers, props.selection]);
  useEffect(() => {
    const action = props.action;
    if (!action || camera.current.scale <= 0) return;
    const { width, height } = size.current;
    switch (action.type) {
      case 'zoom-in': case 'zoom-out': zoom(action.type === 'zoom-in' ? 1.42 : 1 / 1.42, width / 2, height / 2); break;
      case 'reset': animate.current({ x: latest.current.location.target[0], y: latest.current.location.target[1], scale: fitScale(latest.current.location, width, height) }); break;
      case 'pan': case 'focus':
        if (action.point) animate.current({ x: action.point[0], y: action.point[1], scale: action.span ? Math.min(6, Math.min(width, height) / action.span) : camera.current.scale });
        break;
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
  }} onPointerUp={event => {
    if (!pointers.current.delete(event.pointerId) || drag.current.moved) return;
    const { left, top } = event.currentTarget.getBoundingClientRect();
    const { width, height } = size.current;
    const { x, y, scale } = camera.current;
    props.onSelect(hit(props.world, x + (event.clientX - left - width / 2) / scale, y - (event.clientY - top - height / 2) / scale, props.layers, Math.min(18, 4 / scale)));
  }} onPointerCancel={event => { pointers.current.delete(event.pointerId); }} onKeyDown={event => {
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
    } else if (event.key === 'Enter') props.onSelect(hit(props.world, x, y, props.layers, 3 / scale));
  }} /><canvas ref={overlay} className="traffic-map" aria-hidden="true" /></>;
}
