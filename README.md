# SmartTraffic

Prototipo de catastro urbano e interurbano en un territorio ficticio de 6 km × 5,24 km. Barcelona, Manhattan y Madrid forman una red triangular de doble calzada alrededor del Lago Altoandino, inspirado en el Titicaca.

![Vista aérea de SmartTraffic](renders/01_aerea_territorio.png)

## Abrir el visor

[Abrir SmartTraffic en GitHub Pages](https://antonioapazaq1701-cmyk.github.io/smarttraffic-world/)

El visor web usa React, TypeScript, Vite, Three.js, React Three Fiber y Drei. Requiere Node.js 24 para compilar. La web compilada solo requiere un navegador moderno con WebGL 2 para el modo 3D.

```powershell
cd web
npm ci
npm run dev
```

Abre la URL impresa por Vite. Para comprobar la compilación de producción, ejecuta `npm run build` y `npm run preview`. La compilación reúne el visor y los archivos territoriales en `web/dist`.

El mapa 2D permite desplazar y acercar la vista, consultar fichas y buscar por nombre o identificador. La escena 3D conserva la ficha y ofrece cámaras orbital, isométrica y cenital. Desde el selector se puede ir al Retiro, a los estadios, al lago, a las islas de totora, a la Isla del Sol, a la Ciudad Universitaria UNA Puno o al parque mirador. Los controles sobre el mapa pausan o reanudan el mismo reloj en ambos modos y ajustan su velocidad entre 0,5× y 4×. Las capas **Vehículos** y **Puntos de interés** se pueden ocultar desde el panel.

El Camp Nou ocupa una supermanzana de Barcelona. El Bernabéu se encuentra en la trama radial de Madrid. Cada ciudad cuenta con un hospital y un colegio. En Manhattan, el campus ficticio inspirado en la Universidad Nacional del Altiplano de Puno distribuye sus facultades, biblioteca, laboratorios y zona deportiva entre tres manzanas.

El desvío Barcelona–Madrid sube al Parque Mirador. Desde la carretera Madrid–Manhattan se accede a la Isla del Sol por un puente de 480 m. Siete plataformas de totora y dos embarcaderos completan el lago. La flota incluye 335 vehículos en 21 circuitos urbanos e interurbanos.

## Escena y plano

| Entrega | Archivo |
| --- | --- |
| Escena editable | [`blender/smarttraffic.blend`](blender/smarttraffic.blend) |
| Territorio completo | [`world.glb`](assets/models/world.glb) |
| Modelos regionales alineados | [`barcelona.glb`](assets/models/barcelona.glb), [`manhattan.glb`](assets/models/manhattan.glb), [`madrid.glb`](assets/models/madrid.glb), [`highway.glb`](assets/models/highway.glb), [`landscape.glb`](assets/models/landscape.glb) |
| Nivel de detalle general para web | [`world_overview.glb`](assets/models/world_overview.glb) |
| Flota reutilizable | [`vehicles.glb`](assets/models/vehicles.glb) y un `vehicle_*.glb` independiente por modelo |
| Plano vectorial completo | [`world_2d.svg`](assets/world_2d.svg) |
| Catastro, grafo y animación | [`data/`](data/), [`points_of_interest.json`](data/points_of_interest.json), [`traffic.json`](data/traffic.json) |
| Renders | [`renders/`](renders/) |
| Capturas del visor | [`output/playwright/`](output/playwright/) |

### Generar de nuevo

Desde la raíz, ejecuta lo siguiente con Blender 5.3. En Windows agrega la ruta a `blender.exe` a `PATH` o invócalo con su ruta completa mediante `&` en PowerShell.

```powershell
blender -b --factory-startup --python-exit-code 1 --python scripts/generate_world.py -- --seed 1701 --render-size 1420
```

El script guarda la escena y el bucle editable en Blender, empaqueta las texturas, exporta los GLB y produce veintitrés renders en PNG. Para regenerar exclusivamente los datos vectoriales con Python 3, ejecuta `python scripts/generate_world.py --data-only`. Si solo necesitas los renders, ejecuta `blender -b --python-exit-code 1 --python scripts/generate_world.py -- --renders-only --render-size 1420`.

Los argumentos `--length`, `--width`, `--gap` y `--city-depth` se expresan en metros. `--width` mide el tramo norte heredado. La extensión hacia Madrid añade 2,74 km al tramo norte. `--density` controla la ocupación de lotes entre 0 y 1. `--bar-min`, `--bar-max` y `--tower-max` controlan alturas en pisos. `--output` permite producir una variante en otra carpeta y `--skip-renders` omite el renderizado. El motor por defecto es Eevee y `--engine cycles` activa Cycles. `--help` enumera los parámetros.

## Validación y publicación

- [Arquitectura, coordenadas y esquema de datos](docs/arquitectura.md)
- [Verificación del escenario y del visor](docs/validacion.md)
- [Publicación en GitHub Pages](docs/publicacion.md)
