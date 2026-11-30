# Validación

Ejecuta `python scripts/validate_exports.py` desde la raíz para verificar los archivos de la semilla 1701. La prueba compara el plano SVG y los JSON con la geometría procedural y verifica que las superficies de los GLB separados conserven las transformaciones del modelo completo. Se revisaron en los renders la cuadrícula achaflanada de Barcelona, las torres y el parque de Manhattan y la continuidad visible de la mediana y los arcenes.

Con las dependencias web instaladas, `node scripts/check-model-precision.mjs` desde `web` decodifica las posiciones Meshopt del Parque Central y comprueba las cotas de acera, césped y senderos con una tolerancia de 2 mm.

La validación procedural recorre las aristas dirigidas y comprueba la conectividad entre las tres ciudades y los accesos al lago y a la cumbre. Verifica interferencias entre edificios y vías, empalmes transversales de calzada, descenso del río y huellas de lanchas dentro del agua. También contrasta la geometría vial a cielo abierto con la superficie terrestre.

Los 21 circuitos validan la proyección del centro y las esquinas de los vehículos más grandes en su calzada. La planificación compara todas las fases cada 0,2 s a lo largo del ciclo, incluyendo un margen por el posible desplazamiento entre muestras. Para contrastar las curvas de Blender con el reloj web, ejecuta desde la raíz lo siguiente.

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

La semilla 1701 genera 2 983 edificios ordinarios, 42 parques y plazas, 1 183 tramos, 655 nodos, 28 puntos de interés y 335 vehículos de siete modelos. Los modelos territoriales regionales conservan el origen métrico de la escena.

La comprobación urbana verifica la pertenencia de cada estadio y equipamiento a su manzana, la llegada de los accesos peatonales a la calle y las conexiones de los dos ramales con las carreteras regionales. También comprueba que la isla quede dentro del lago y que la carretera llegue a tierra firme.

En la compilación de producción servida localmente, Chrome con Intel UHD Graphics cargó la primera escena WebGL en 1,79 s a 1 440 × 900 px. Durante una transición entre cámaras se observaron 15 intervalos, con mediana de 20,9 ms y percentil 90 de 152,9 ms. Esa medición incluye el cambio de modelos. La prueba también verificó los controles, la navegación a la universidad e isla y una ventana móvil de 390 × 844 px.
