# Validación

Ejecuta `python scripts/validate_exports.py` desde la raíz para verificar los archivos de la semilla 1701. La prueba compara el plano SVG y los JSON con la geometría procedural y verifica que las superficies de los GLB separados conserven las transformaciones del modelo completo. Se revisaron en los renders la cuadrícula achaflanada de Barcelona, las torres y el parque de Manhattan y la continuidad visible de la mediana y los arcenes.

Con las dependencias web instaladas, `node scripts/check-model-precision.mjs` desde `web` decodifica las posiciones Meshopt exportadas y comprueba que la acera, el césped y los senderos del Parque Central mantengan sus cotas con una tolerancia de 2 mm.

La validación procedural recorre el grafo en dirección de sus aristas y comprueba la conectividad entre ambas ciudades y el resto de nodos. Controla interferencias entre edificios y vías, solapamientos dentro de manzana, posición de árboles y continuidad de los bordes de calzada entre tramos. También muestrea la separación vertical entre la superficie de la carretera y el terreno.

## Pruebas del visor

La prueba de navegación es `web/scripts/smoke.mjs`. Para ejecutarla con Playwright CLI, abre primero una sesión sobre la URL local o publicada. La prueba espera el mapa, verifica los controles y la búsqueda, comprueba la selección directa en 3D y que la ficha se conserva al cambiar de modo. También revisa una ventana de 390 px y registra el tiempo de carga del modelo y los intervalos entre cuadros durante una transición. Las capturas se guardan en `output/playwright`.

```powershell
cd web
New-Item -ItemType Directory -Force ../output/playwright
npx --package @playwright/cli playwright-cli -s=smarttraffic open http://127.0.0.1:4187/ --browser=chrome
npx --package @playwright/cli playwright-cli -s=smarttraffic run-code --filename=scripts/smoke.mjs
```

El puerto es un ejemplo. Puedes servir esa URL mediante `npm run dev -- --host 127.0.0.1 --port 4187` o sustituirla por la URL que informe Vite.

## Resultado local

La semilla 1701 produjo 2 385 edificios, 30 parques y plazas, 907 tramos, 492 nodos y 3 765 árboles. Los cuatro GLB regionales reproducen las transformaciones de las 308 mallas de superficies del modelo completo. La escena editable abrió en Blender 5.3 con escala 1 m por unidad, 20 colecciones y nueve cámaras.

En Chrome con Intel UHD Graphics y una ventana de 1 440 × 900 px, la carga local de la vista 3D general tomó aproximadamente 0,92 s. Una transición en calidad media registró 52 intervalos de navegador, con mediana de 13,9 ms y percentil 90 de 20,9 ms. Son mediciones de una ejecución en ese equipo. La interfaz móvil se comprobó en una ventana de 390 px.
