# Validación

Ejecuta `python scripts/validate_exports.py` desde la raíz para verificar los archivos de la semilla 1701. La prueba compara el plano SVG y los JSON con la geometría procedural y verifica que las superficies de los GLB separados conserven las transformaciones del modelo completo. Se revisaron en los renders la cuadrícula achaflanada de Barcelona, las torres y el parque de Manhattan y la continuidad visible de la mediana y los arcenes.

Con las dependencias web instaladas, `node scripts/check-model-precision.mjs` desde `web` decodifica las posiciones Meshopt del Parque Central y comprueba las cotas de acera, césped y senderos con una tolerancia de 2 mm.

La validación procedural recorre las aristas dirigidas y comprueba la conectividad entre las tres ciudades y los accesos al lago y a la cumbre. Verifica interferencias entre edificios y vías, empalmes transversales de calzada, descenso del río y huellas de lanchas dentro del agua. También contrasta la geometría vial a cielo abierto con la superficie terrestre.

Los nueve circuitos validan la proyección del centro y las esquinas de los vehículos más grandes en su calzada. La planificación compara todas las fases cada 0,2 s a lo largo del ciclo, incluyendo un margen por el posible desplazamiento entre muestras. Para contrastar las curvas de Blender con el reloj web, ejecuta desde la raíz lo siguiente.

```powershell
blender -b blender/smarttraffic.blend --python-exit-code 1 --python scripts/validate_animation.py
```

## Pruebas del visor

La prueba de navegación es `web/scripts/smoke.mjs`. Verifica que las instancias se dibujan y se mueven en 2D y 3D, pausa, reanudación, cambio de velocidad y visibilidad. También comprueba las fichas del lago, los estadios y los parques, y revisa una ventana de 390 px. Las capturas se guardan en `output/playwright`.

```powershell
cd web
New-Item -ItemType Directory -Force ../output/playwright
npx --package @playwright/cli playwright-cli -s=smarttraffic open http://127.0.0.1:4187/ --browser=chrome
npx --package @playwright/cli playwright-cli -s=smarttraffic run-code --filename=scripts/smoke.mjs
```

El puerto es un ejemplo. Puedes servir esa URL mediante `npm run dev -- --host 127.0.0.1 --port 4187` o sustituirla por la URL que informe Vite.

## Resultado local

La semilla 1701 genera 3 084 edificios, 42 parques y plazas, 1 182 tramos, 654 nodos, 17 puntos de interés y 54 vehículos de siete modelos. Los modelos territoriales regionales conservan el origen métrico de la escena.

Se probaron el visor y los controles de animación con Chrome e Intel UHD Graphics. En una ventana de 1 440 × 900 px, la vista 3D general tardó 1,37 s en cargar desde el servidor local. Una transición en calidad media registró una mediana de 27,7 ms y un percentil 90 de 55,6 ms entre cuadros. Se revisó también la presentación en una ventana de 390 px.
