# SmartTraffic

Prototipo de catastro urbano e interurbano para un territorio ficticio de 6 km × 2,5 km. Barcelona y Manhattan cuentan con cuadrículas propias, separadas por un corredor natural y unidas por una carretera de doble calzada.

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

El mapa 2D permite desplazar y acercar la vista, consultar la ficha de un edificio, vía o parque, ocultar capas y buscar por identificador. El modo 3D conserva la ficha y tiene cámaras orbital, isométrica y cenital. El selector de ubicación incluye el Parque Central, la Avinguda Diagonal y una panorámica a ras de carretera. El botón de ayuda del visor reúne los gestos y atajos.

## Escena y plano

| Entrega | Archivo |
| --- | --- |
| Escena editable | [`blender/smarttraffic.blend`](blender/smarttraffic.blend) |
| Territorio completo | [`world.glb`](assets/models/world.glb) |
| Modelos regionales alineados | [`barcelona.glb`](assets/models/barcelona.glb), [`manhattan.glb`](assets/models/manhattan.glb), [`highway.glb`](assets/models/highway.glb), [`landscape.glb`](assets/models/landscape.glb) |
| Nivel de detalle general para web | [`world_overview.glb`](assets/models/world_overview.glb) |
| Plano vectorial completo | [`world_2d.svg`](assets/world_2d.svg) |
| Catastro y grafo | [`data/`](data/) |
| Renders | [`renders/`](renders/) |
| Capturas del visor | [`output/playwright/`](output/playwright/) |

### Generar de nuevo

Desde la raíz, ejecuta lo siguiente con Blender 5.3. En Windows agrega la ruta a `blender.exe` a `PATH` o invócalo con su ruta completa mediante `&` en PowerShell.

```powershell
blender -b --factory-startup --python-exit-code 1 --python scripts/generate_world.py -- --seed 1701 --render-size 1420
```

El script guarda la escena, empaqueta las texturas procedurales, exporta los GLB y produce nueve renders en PNG. Para regenerar exclusivamente los datos vectoriales con Python 3, ejecuta `python scripts/generate_world.py --data-only`. Si solo necesitas los renders, ejecuta `blender -b --python-exit-code 1 --python scripts/generate_world.py -- --renders-only --render-size 1420`.

Los argumentos `--length`, `--width`, `--gap` y `--city-depth` se expresan en metros. `--density` controla la ocupación de lotes entre 0 y 1. `--bar-min`, `--bar-max` y `--tower-max` controlan alturas en pisos. `--output` permite producir una variante en otra carpeta y `--skip-renders` omite el renderizado. El valor por defecto de `--engine` es `eevee` y se puede elegir `cycles`. `--help` enumera los parámetros y el script valida las combinaciones de dimensiones.

## Validación y publicación

- [Arquitectura, coordenadas y esquema de datos](docs/arquitectura.md)
- [Verificación del escenario y del visor](docs/validacion.md)
- [Publicación en GitHub Pages](docs/publicacion.md)
