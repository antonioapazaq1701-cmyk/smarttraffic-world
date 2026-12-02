import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { CarFront, CircleHelp, Layers3, Map, Minus, Plus, RotateCcw, TrafficCone, X } from 'lucide-react';
import Map2D from './Map2D';
import { layersDefault, loadWorld, number, type ViewAction, type Viewport, type World } from './data';
import './style.css';

const Scene3D = lazy(() => import('./Scene3D'));
const sections = [
  { id: 'world', label: 'Mapa general', icon: Map },
  { id: 'vehicles', label: 'Catálogo de vehículos', icon: CarFront },
  { id: 'road_equipment', label: 'Catálogo de semáforos y señalización', icon: TrafficCone },
] as const;
type Section = typeof sections[number]['id'];

function IconButton({ label, children, onClick }: { label: string; children: ReactNode; onClick: () => void }) {
  return <button type="button" className="icon-button" aria-label={label} title={label} onClick={onClick}>{children}</button>;
}

function ScaleBar({ viewport }: { viewport?: Viewport }) {
  if (!viewport) return null;
  const mpp = viewport.metresPerPixel;
  const power = Math.pow(10, Math.floor(Math.log10(mpp * 110)));
  const metres = ([10, 5, 2.5, 2, 1].find(n => n * power <= mpp * 110) ?? 1) * power;
  return <div className="scale" aria-label="Escala del mapa">
    <span>{metres >= 1000 ? `${number.format(metres / 1000)} km` : `${number.format(metres)} m`}</span>
    <i style={{ width: `${metres / mpp}px` }} />
  </div>;
}

function App() {
  const [section, setSection] = useState<Section>('world');
  const [mapMode, setMapMode] = useState<'2D' | '3D'>('2D');
  const [world, setWorld] = useState<World>();
  const [loadError, setLoadError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [viewport, setViewport] = useState<Viewport>();
  const [action, setAction] = useState<ViewAction>();
  const sequence = useRef(0);
  const help = useRef<HTMLDialogElement>(null);
  const showMap = section === 'world' && mapMode === '2D';
  const title = sections.find(item => item.id === section)!.label;

  useEffect(() => {
    let active = true;
    loadWorld().then(result => { if (active) setWorld(result); }).catch(() => { if (active) setLoadError(true); });
    return () => { active = false; };
  }, [attempt]);

  const changeSection = (value: Section) => {
    setSection(value);
    setAction(undefined);
  };

  return <div className="shell">
    <header className="header">
      <div className="brand"><span className="brand-icon" aria-hidden="true"><Layers3 size={20} strokeWidth={1.75} /></span>
        <div><strong>SmartTraffic</strong><span>Catastro territorial</span></div>
      </div>
      <nav className="sections" aria-label="Apartados de SmartTraffic">
        {sections.map(({ id, label, icon: Icon }) => <button key={id} type="button" aria-pressed={section === id} onClick={() => changeSection(id)}>
          <Icon size={17} aria-hidden="true" /><span>{label}</span>
        </button>)}
      </nav>
      <IconButton label="Cómo explorar" onClick={() => help.current?.showModal()}><CircleHelp size={19} /></IconButton>
    </header>
    <main className="stage" aria-label={title}>
      <div className="viewer-heading">
        <h1>{title}</h1>
        {section === 'world' && <div className="mode" role="group" aria-label="Dimensión del mapa">
          {(['2D', '3D'] as const).map(mode => <button key={mode} type="button" aria-pressed={mapMode === mode}
            onClick={() => { setMapMode(mode); setAction(undefined); }}>{mode}</button>)}
        </div>}
      </div>
      {showMap ? (
        world ? <Map2D world={world} frame={world.metadata.frame} layers={layersDefault} action={action} onViewport={setViewport} />
          : loadError ? <div className="stage-message" role="alert">No se pudo cargar el mapa.
            <button type="button" onClick={() => { setLoadError(false); setAttempt(attempt + 1); }}>Reintentar</button></div>
          : <div className="stage-message" role="status">Cargando el mapa…</div>
      ) : <Suspense fallback={<div className="stage-message" role="status">Cargando visor 3D…</div>}>
        <Scene3D key={section} model={section} action={action} />
      </Suspense>}
      {(!showMap || world) && <div className="map-controls"><div className="zoom-stack" role="group" aria-label="Controles de navegación">
        {([
          ['zoom-in', 'Acercar', Plus], ['zoom-out', 'Alejar', Minus], ['reset', 'Restablecer encuadre', RotateCcw],
        ] as const).map(([type, label, Icon]) => <IconButton key={type} label={label}
          onClick={() => setAction({ type, id: ++sequence.current })}><Icon size={19} /></IconButton>)}
      </div></div>}
      {showMap && <ScaleBar viewport={viewport} />}
    </main>
    <dialog className="help" ref={help} aria-labelledby="help-title">
      <div className="section-heading"><h2 id="help-title">Cómo explorar</h2><IconButton label="Cerrar ayuda" onClick={() => help.current?.close()}><X size={18} /></IconButton></div>
      <dl>
        <dt>Mapa 2D</dt><dd>Arrastra para desplazarte. Acerca con la rueda, el gesto de pellizcar o los botones. El lienzo admite las flechas y las teclas + y −.</dd>
        <dt>Escenas 3D</dt><dd>Arrastra para girar. Usa el botón derecho del ratón, dos dedos o las flechas para desplazar la cámara. Acerca con la rueda o con dos dedos.</dd>
      </dl>
    </dialog>
  </div>;
}

createRoot(document.getElementById('root')!).render(<App />);
