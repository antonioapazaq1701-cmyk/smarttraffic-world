import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { ArrowDownRight, ArrowRight, Box, Building2, CarFront, ChevronDown, ChevronRight, CircleHelp, Crosshair, Grid2X2, Landmark, Layers3,
  Map as MapIcon, MapPin, Maximize, Minimize, Minus, Mountain, PanelLeftClose, PanelLeftOpen, Pause, Play, Plus, RotateCcw, Route, Search, Trees, Waves, X } from 'lucide-react';
import Map2D from './Map2D';
import { featureLayer, landmarkTypes, layersDefault, loadWorld, number, polygonBounds, regionNames, roadTypes,
  type Layer, type Layers, type Location, type LocationId, type Orientation, type Quality, type Selection, type ViewAction, type Viewport, type World, type XY } from './data';
import './style.css';
import { TrafficClock } from './traffic';

const Scene3D = lazy(() => import('./Scene3D'));
const layerConfig = [
  ['roads', 'Red vial', '#52676b', Route], ['sidewalks', 'Aceras y manzanas', '#c2ae83', Grid2X2], ['buildings', 'Edificios', '#b18066', Building2],
  ['parks', 'Parques y plazas', '#809962', MapPin], ['vegetation', 'Vegetación', '#527b57', Trees], ['terrain', 'Terreno y senderos', '#a0ac7b', Mountain],
  ['landmarks', 'Puntos de interés', '#4e7890', Landmark],
  ['vehicles', 'Vehículos', '#587795', CarFront],
] as const;
const shortcuts = [
  ['world', 'Territorio completo', MapIcon, 'world'], ['barcelona', 'Barcelona', Grid2X2, 'bar'],
  ['manhattan', 'Manhattan', Building2, 'man'], ['madrid', 'Madrid', Landmark, 'mad'], ['lake', 'Lago Altoandino', Waves, 'water'], ['highway', 'Red interurbana', Route, 'road'],
] as const;
const qualityNames: Record<Quality, string> = { low: 'Baja', medium: 'Media', high: 'Alta' };
const orientationNames: Record<Orientation, string> = { orbital: 'Orbital', iso: 'Isométrica', top: 'Cenital' };

function IconButton({ label, children, onClick, className = '' }: { label: string; children: ReactNode; onClick: () => void; className?: string }) {
  return <button type="button" className={`icon-button ${className}`} title={label} aria-label={label} onClick={onClick}>{children}</button>;
}

function Brand() {
  return <div className="brand"><span className="brand-icon" aria-hidden="true"><Layers3 size={20} strokeWidth={1.75} /></span>
    <div><strong>SmartTraffic</strong><span>Catastro territorial</span></div>
  </div>;
}

function MiniMap({ world, viewport, onPan }: { world: World; viewport?: Viewport; onPan: (point: XY) => void }) {
  const [x0, y0, x1, y1] = world.metadata.bounds;
  const width = x1 - x0, height = y1 - y0;
  const avenue = world.network.edges.filter(r => r.direction === 'eastbound' || r.direction === 'southbound');
  const scale = viewport?.metresPerPixel ?? width / 700;
  const vx = Math.min(width, (viewport?.width ?? 700) * scale), vy = Math.min(height, (viewport?.height ?? 350) * scale);
  const cx = viewport?.x ?? 0, cy = -(viewport?.y ?? 0);
  return <div className="minimap"><span>Mapa de situación</span>
    <button aria-label="Centrar mapa desde el mapa de situación" title="Clic para centrar la vista" onClick={event => {
      const box = event.currentTarget.getBoundingClientRect();
      onPan(event.detail ? [x0 + (event.clientX - box.left) / box.width * width, y1 - (event.clientY - box.top) / box.height * height] : [(x0 + x1) / 2, (y0 + y1) / 2]);
    }}>
      <svg viewBox={`${x0} ${-y1} ${width} ${height}`} preserveAspectRatio="none" aria-hidden="true">
        <polygon points={world.metadata.outline.map(p => `${p[0]},${-p[1]}`).join(' ')} fill="#d7e0c5" />
        {world.regions.map(r => r.urbanPolygon ? <polygon key={r.id} points={r.urbanPolygon.map(p => `${p[0]},${-p[1]}`).join(' ')} fill="#bca17d" />
          : r.urbanBounds && <rect key={r.id} x={r.urbanBounds[0]} y={-r.urbanBounds[3]} width={r.urbanBounds[2] - r.urbanBounds[0]}
            height={r.urbanBounds[3] - r.urbanBounds[1]} fill={r.id === 'CITY_BARCELONA' ? '#c49276' : '#8da2a2'} />)}
        {avenue.map(r => <polyline key={r.id} points={r.geometry.map(p => `${p[0]},${-p[1]}`).join(' ')} stroke="#4d6564" strokeWidth="43" fill="none" />)}
        {world.parks.filter(p => p.type === 'central' || p.type === 'retreat').map(p => <polygon key={p.id} points={p.polygon.map(v => `${v[0]},${-v[1]}`).join(' ')} fill="#69875e" />)}
        {world.landmarks.filter(p => p.featureType === 'lake').map(p => <polygon key={p.id} points={p.polygon.map(v => `${v[0]},${-v[1]}`).join(' ')} fill="#779eae" />)}
        {world.landmarks.filter(p => p.featureType === 'island').map(p => <polygon key={p.id} points={p.polygon.map(v => `${v[0]},${-v[1]}`).join(' ')} fill="#87976b" />)}
        <rect x={cx - vx / 2} y={cy - vy / 2} width={vx} height={vy} fill="#fcffed49" stroke="#2e5a49" vectorEffect="non-scaling-stroke" strokeWidth="1.5" />
        <line x1={cx - 95} x2={cx + 95} y1={cy} y2={cy} stroke="#294c3d" vectorEffect="non-scaling-stroke" />
        <line x1={cx} x2={cx} y1={cy - 95} y2={cy + 95} stroke="#294c3d" vectorEffect="non-scaling-stroke" />
      </svg>
    </button>
  </div>;
}

function ScaleBar({ viewport, mode }: { viewport?: Viewport; mode: '2D' | '3D' }) {
  const mpp = viewport?.metresPerPixel ?? 10;
  const guess = mpp * 110;
  const power = Math.pow(10, Math.floor(Math.log10(guess)));
  const length = ([10, 5, 2.5, 2, 1].find(n => n * power <= guess) ?? 1) * power;
  return <div className="scale" aria-label={mode === '3D' ? 'Escala aproximada en el centro de la vista' : 'Escala del mapa'}>
    <span>{mode === '3D' ? '≈ ' : ''}{length >= 1000 ? `${number.format(length / 1000)} km` : `${number.format(length)} m`}</span>
    <i style={{ width: `${length / mpp}px` }} />
  </div>;
}

function Details({ item, onClear }: { item?: Selection; onClear: () => void }) {
  if (!item) return <div className="empty-selection"><Crosshair size={17} aria-hidden="true" /><span>Selecciona un elemento del mapa.</span></div>;
  const title = item.kind === 'building' ? item.style : item.name;
  const fields: [string, string | number][] = [['Identificador', item.id], ['Región', regionNames[item.region]]];
  if (item.kind === 'building') fields.push(['Manzana', item.blockId], ['Pisos', item.floors], ['Altura', `${number.format(item.height)} m`], ['Huella', `${number.format(item.area)} m²`]);
  if (item.kind === 'road') fields.push(['Tipo', roadTypes[item.type]], ['Longitud', `${number.format(item.length)} m`], ['Ancho', `${number.format(item.width)} m`],
    ['Carriles', item.lanes], ['Sentido', item.destination ? `Hacia ${regionNames[item.destination]}` :
      { both: 'Bidireccional', eastbound: 'Hacia Manhattan', westbound: 'Hacia Barcelona', southbound: 'Hacia el sur', northbound: 'Hacia el norte', counterclockwise: 'Antihorario' }[item.direction]],
    ['Nodo inicial', item.start], ['Nodo final', item.end], ['Tramos adyacentes', item.connections.length]);
  if (item.kind === 'park') fields.push(['Manzana', item.blockId], ['Superficie', `${number.format(item.area)} m²`], ['Senderos', item.paths.length]);
  if (item.kind === 'landmark') {
    fields.push(['Tipo', landmarkTypes[item.featureType]], ['Cota local', `${number.format(item.elevation)} m`]);
    if (item.blockId) fields.push(['Manzana', item.blockId]);
    if (item.paths?.length) fields.push(['Accesos peatonales', item.paths.length]);
    if (item.area > 10) fields.push(['Superficie', `${number.format(item.area)} m²`]);
    if (item.roadIds?.length) fields.push(['Vías asociadas', item.roadIds.join(', ')]);
  }
  if (item.kind === 'road' && item.structureId) fields.push(['Estructura', item.structureId]);
  return <div className="details" aria-live="polite"><div className="detail-title"><strong>{title}</strong><IconButton label="Quitar selección" onClick={onClear}><X size={16} /></IconButton></div>
    <dl>{fields.map(([label, value]) => <div key={label}><dt>{label}</dt><dd className={label === 'Identificador' || label.includes('Nodo') ? 'code' : undefined}>{value}</dd></div>)}</dl>
  </div>;
}

function FeatureSearch({ world, onChoose }: { world: World; onChoose: (item: Selection) => void }) {
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const q = query.trim().toLocaleLowerCase('es');
  const matches = useMemo(() => {
    if (q.length < 2) return [];
    const items = [...world.lookup.values()].filter(item => (item.id + ' ' + (item.kind === 'building' ? item.style : item.kind === 'landmark' ? item.name + ' ' + landmarkTypes[item.featureType] : item.name)).toLocaleLowerCase('es').includes(q));
    return items.sort((a, b) => Number(b.id.toLowerCase() === q) - Number(a.id.toLowerCase() === q)).slice(0, 7);
  }, [q, world]);
  const choose = (item: Selection) => { onChoose(item); setQuery(''); setOpen(false); };
  const submit = (event: FormEvent) => { event.preventDefault(); if (matches[0]) choose(matches[0]); };
  return <form className="search" role="search" onSubmit={submit} onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
  }}>
    <Search size={16} aria-hidden="true" />
    <input type="search" aria-label="Buscar por identificador o nombre" placeholder="Buscar por ID o nombre" value={query}
      onChange={event => { setQuery(event.target.value); setOpen(true); }} onFocus={() => setOpen(true)}
      onKeyDown={event => { if (event.key === 'Escape') setOpen(false); }} />
    {open && q.length >= 2 && <div className="search-results">
      {matches.length ? matches.map(item => <button type="button" key={item.id} onClick={() => choose(item)}><span>{item.kind === 'building' ? item.style : item.name}</span><small>{item.id}</small></button>)
        : <span role="status">No se encontraron elementos.</span>}
    </div>}
  </form>;
}

function Help({ close }: { close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return <dialog ref={dialog} onClose={close} className="help"><div className="section-heading"><h2>Cómo usar el visor</h2><IconButton label="Cerrar ayuda" onClick={close}><X size={18} /></IconButton></div>
    <dl><dt>Mapa 2D</dt><dd>Arrastra para desplazar y usa la rueda o dos dedos para acercar. Con el mapa enfocado, usa las flechas, + y −. Pulsa Intro para seleccionar en el centro.</dd>
      <dt>Escena 3D</dt><dd>Arrastra para orbitar y usa el botón derecho o dos dedos para desplazar. Usa la rueda o el gesto de pinza para acercar.</dd>
      <dt>Catastro</dt><dd>Pulsa un elemento o búscalo por su identificador o nombre. Puedes cambiar de vista y conservar su ficha.</dd>
      <dt>Vehículos</dt><dd>Reproduce, pausa o cambia la velocidad sobre el mapa. El interruptor Vehículos controla su visibilidad en los dos modos.</dd></dl>
  </dialog>;
}

function Viewer({ world }: { world: World }) {
  const [mode, setMode] = useState<'2D' | '3D'>('2D');
  const [locationId, setLocation] = useState<LocationId>('world');
  const [layers, setLayers] = useState<Layers>(layersDefault);
  const [selection, setSelection] = useState<Selection>();
  const [viewport, setViewport] = useState<Viewport>();
  const [action, setAction] = useState<ViewAction>();
  const [orientation, setOrientation] = useState<Orientation>('orbital');
  const [quality, setQuality] = useState<Quality>('medium');
  const [playing, setPlaying] = useState(() => !matchMedia('(prefers-reduced-motion: reduce)').matches);
  const [speed, setSpeed] = useState(1);
  const [traffic] = useState(() => new TrafficClock(world.traffic, playing));
  const [sidebar, setSidebar] = useState(() => window.matchMedia('(min-width: 760px)').matches);
  const [showHelp, setHelp] = useState(false);
  const [full, setFull] = useState(false);
  const [notice, setNotice] = useState('');
  const shell = useRef<HTMLDivElement>(null);
  const counter = useRef(0);
  const location = world.metadata.locations.find(l => l.id === locationId) as Location;
  const region = locationId === 'barcelona' || locationId === 'diagonal' || locationId === 'camp' ? 'CITY_BARCELONA'
    : locationId === 'manhattan' || locationId === 'central-park' || locationId === 'university' ? 'CITY_MANHATTAN'
    : locationId === 'madrid' || locationId === 'retiro' || locationId === 'glorieta' || locationId === 'bernabeu' ? 'CITY_MADRID'
    : locationId === 'highway' || locationId === 'panorama' ? 'INTERURBAN_ZONE' : undefined;
  const totals = useMemo(() => {
    const onlyRegion = (item: { region: string }) => !region || item.region === region;
    return [world.buildings.filter(onlyRegion).length, world.parks.filter(onlyRegion).length,
      world.network.edges.filter(onlyRegion).length, world.network.nodes.filter(n => onlyRegion(n) && n.type !== 'station').length];
  }, [world, region]);

  useEffect(() => { traffic.configure(playing, speed); }, [traffic, playing, speed]);

  useEffect(() => {
    const sync = () => setFull(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', sync);
    return () => document.removeEventListener('fullscreenchange', sync);
  }, []);
  useEffect(() => {
    if (!notice) return;
    const timeout = window.setTimeout(() => setNotice(''), 3600);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  const syncViewport = useCallback((v: Viewport) => {
    setViewport(p => p && Math.abs(v.x - p.x) < 0.24 && Math.abs(v.y - p.y) < 0.24 && Math.abs(v.metresPerPixel - p.metresPerPixel) < 0.004
      && Math.abs(v.bearing - p.bearing) < 0.2 && v.width === p.width && v.height === p.height ? p : v);
  }, []);

  function command(type: ViewAction['type'], point?: XY, span?: number, elevation?: number) {
    counter.current += 1;
    setAction({ id: counter.current, type, point, span, elevation });
  }
  function go(id: LocationId) {
    if (id === locationId) command('reset');
    else { setAction(undefined); setLocation(id); }
    if (id === 'panorama') { setMode('3D'); setOrientation('orbital'); }
    if (window.innerWidth < 760) setSidebar(false);
  }
  function changeMode(value: '2D' | '3D') { setAction(undefined); setMode(value); }
  function inspect(item?: Selection) { setSelection(item); }
  function searchTo(item: Selection) {
    const [a, b, c, d] = polygonBounds(item.polygon);
    setSelection(item);
    setLayers(current => ({ ...current, [featureLayer[item.kind]]: true }));
    const elevation = item.kind === 'building' ? item.base + item.height * .2 : item.kind === 'road' ? item.geometry[0][2] : item.elevation;
    command('focus', [(a + c) / 2, (b + d) / 2], Math.max(120, (c - a) * 1.65, (d - b) * 1.65), elevation);
  }
  const changeLayer = (layer: Layer) => setLayers(prev => ({ ...prev, [layer]: !prev[layer] }));
  async function fullscreen() {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (shell.current?.requestFullscreen) await shell.current.requestFullscreen();
      else setNotice('Pantalla completa no disponible en este navegador.');
    } catch { setNotice('El navegador no permitió la pantalla completa.'); }
  }

  return <div ref={shell} className={`shell ${sidebar ? 'panel-open' : ''}`}>
    <header className="header">
      <Brand />
      <div className="header-tools">
        <div className="mode" aria-label="Modo de visualización">
          <button aria-label="Mapa 2D" aria-pressed={mode === '2D'} onClick={() => changeMode('2D')}><MapIcon size={16} /><span>Mapa</span><small>2D</small></button>
          <button aria-label="Escena 3D" aria-pressed={mode === '3D'} onClick={() => changeMode('3D')}><Box size={16} /><span>Escena</span><small>3D</small></button>
        </div>
        <IconButton label="Cómo usar el visor" onClick={() => setHelp(true)} className="help-button"><CircleHelp size={19} /></IconButton>
      </div>
    </header>

    <div className="workspace">
      {sidebar && <aside className="sidebar" aria-label="Panel catastral">
        <div className="sidebar-title"><h2>Explorar</h2><IconButton label="Plegar panel" onClick={() => setSidebar(false)}><PanelLeftClose size={18} /></IconButton></div>
        <FeatureSearch world={world} onChoose={searchTo} />
        <section className="panel-section"><h3>Ubicaciones</h3><nav aria-label="Ubicaciones principales">
          {shortcuts.map(([id, label, Icon, marker]) => <button key={id} className={`place ${id === locationId ? 'current' : ''}`} aria-current={id === locationId ? 'location' : undefined} onClick={() => go(id)}>
            <span className={`place-marker ${marker}`}><Icon size={15} /></span><span>{label}</span><ChevronRight className="place-arrow" size={16} />
          </button>)}
        </nav></section>
        <section className="panel-section"><h3>Capas</h3><div className="layer-list">
          {layerConfig.map(([id, label, color, Icon]) => <label key={id} className="layer">
            <Icon size={16} className="layer-icon" style={{ color }} /><span>{label}</span><input type="checkbox" role="switch" checked={layers[id]} onChange={() => changeLayer(id)} />
          </label>)}
        </div></section>
        <section className="panel-section selection-section"><h3>Ficha catastral</h3><Details item={selection} onClear={() => setSelection(undefined)} /></section>
      </aside>}

      <main className="main">
        <div className="stage-toolbar">
          {!sidebar && <IconButton label="Abrir panel" onClick={() => setSidebar(true)}><PanelLeftOpen size={19} /></IconButton>}
          <div className="select location-select"><MapPin size={16} /><select aria-label="Ubicación de la cámara" value={locationId} onChange={e => go(e.target.value as LocationId)}>
            {world.metadata.locations.map(l => <option key={l.id} value={l.id}>{l.name}</option>)}
          </select><ChevronDown size={14} className="chevron" /></div>
          {mode === '3D' && <>
            <div className="select orientation-select"><Box size={15} /><select aria-label="Orientación de cámara" value={orientation} onChange={e => setOrientation(e.target.value as Orientation)}>
              {Object.entries(orientationNames).map(([id, label]) => <option value={id} key={id}>{label}</option>)}
            </select><ChevronDown size={14} className="chevron" /></div>
            <div className="select quality-select"><select aria-label="Calidad gráfica" value={quality} onChange={e => setQuality(e.target.value as Quality)}>
              {Object.entries(qualityNames).map(([id, label]) => <option value={id} key={id}>{label}</option>)}
            </select><ChevronDown size={14} className="chevron" /></div>
          </>}
          <div className="toolbar-spacer" />
          {selection && !sidebar && <button className="selection-trigger" onClick={() => setSidebar(true)} title="Abrir ficha catastral"><Crosshair size={16} /><span>Ficha</span></button>}
          <IconButton label="Restablecer cámara" onClick={() => command('reset')}><RotateCcw size={17} /></IconButton>
          <IconButton label={full ? 'Salir de pantalla completa' : 'Pantalla completa'} onClick={fullscreen}>{full ? <Minimize size={18} /> : <Maximize size={18} />}</IconButton>
        </div>
        <div className="stage" data-mode={mode}>
          {mode === '2D' ? <Map2D world={world} location={location} layers={layers} selection={selection} action={action} traffic={traffic} onSelect={inspect} onViewport={syncViewport} />
            : <Suspense fallback={<div className="stage-message" role="status"><span className="spinner" /> Preparando vista 3D</div>}>
              <Scene3D world={world} location={location} layers={layers} selection={selection} action={action} orientation={orientation} quality={quality} traffic={traffic}
                onSelect={inspect} onViewport={syncViewport} onFallback={() => changeMode('2D')} />
            </Suspense>}
          <div className="traffic-controls" role="group" aria-label="Animación vehicular">
            <IconButton label={playing ? 'Pausar animación' : 'Reproducir animación'} onClick={() => setPlaying(value => !value)}>
              {playing ? <Pause size={17} /> : <Play size={17} />}
            </IconButton>
            <label className="select"><select aria-label="Velocidad de animación" value={speed} onChange={event => setSpeed(Number(event.target.value))}>
              {[0.5, 1, 2, 4].map(rate => <option key={rate} value={rate}>{number.format(rate)}×</option>)}
            </select><ChevronDown size={13} className="chevron" /></label>
          </div>
          <div className="map-controls">
            <button className="compass" aria-label="Orientar hacia el norte" title="Orientar hacia el norte" onClick={() => command('north')}>
              <span>N<svg style={{ transform: `rotate(${viewport?.bearing ?? 0}deg)` }} width="18" height="19" viewBox="0 0 18 19" aria-hidden="true"><path d="M9 1 17 16 9 12.3 1 16Z" fill="#2a5546" /><path d="M9 1v11.3L1 16Z" fill="#8aa58b" /></svg></span>
            </button>
            <div className="zoom-stack"><IconButton label="Acercar" onClick={() => command('zoom-in')}><Plus size={19} /></IconButton>
              <IconButton label="Alejar" onClick={() => command('zoom-out')}><Minus size={19} /></IconButton></div>
          </div>
          <ScaleBar viewport={viewport} mode={mode} />
          <MiniMap world={world} viewport={viewport} onPan={point => command('pan', point)} />
          {notice && <div className="notice" role="status">{notice}</div>}
        </div>
        <footer className="statusbar" aria-label="Resumen territorial">
          <div className="totals">{([
            [Building2, 'Edificios'], [Trees, 'Parques y plazas'], [Route, 'Tramos viales'], [Crosshair, 'Intersecciones y accesos'],
          ] as const).map(([Icon, label], i) => <span key={label} title={label}><Icon size={14} aria-hidden="true" /><b>{number.format(totals[i])}</b><span>{label}</span></span>)}</div>
          <div className="coordinates" title="Coordenadas cartesianas locales en metros"><ArrowDownRight size={14} /><span>X {number.format(Math.round(viewport?.x ?? 0))} m</span><span>Y {number.format(Math.round(viewport?.y ?? 0))} m</span></div>
        </footer>
      </main>
    </div>
    {showHelp && <Help close={() => setHelp(false)} />}
  </div>;
}

function App() {
  const [world, setWorld] = useState<World>();
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    loadWorld().then(data => { if (active) setWorld(data); }).catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [attempt]);
  if (world) return <Viewer world={world} />;
  return <div className="shell"><header className="header"><Brand /></header><main className="initial">
    <div className="stage-message" role="status">{error ? <><strong>No se pudieron cargar los datos del territorio.</strong>
      <button onClick={() => { setError(false); setAttempt(a => a + 1); }}>Reintentar <ArrowRight size={15} /></button></> : <><span className="spinner" /> Cargando el catastro</>}</div>
  </main></div>;
}

createRoot(document.getElementById('root')!).render(<App />);
