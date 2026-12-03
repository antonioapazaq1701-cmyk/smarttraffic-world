# Validación

Desde la raíz, comprueba los archivos distribuidos y abre las tres escenas en Blender para verificar los componentes editables.

```powershell
python scripts/validate_exports.py
blender -b --factory-startup --python-exit-code 1 --python scripts/validate_blender.py
```

La validación territorial comprueba 655 nodos, 1 183 tramos, 2 983 edificios y 42 parques y plazas. Contrasta la red vial y las huellas con los JSON, el plano SVG y las teselas del GLB. La validación de archivos comprueba que cada modelo contiene una escena, que los 22 vehículos y 39 piezas viales tienen identificadores únicos, y que las 24 lentes usan materiales independientes. La prueba nativa comprueba la escala, las escenas estáticas de los catálogos y los pivotes de las ruedas. También compara la posición de los 1.800 peatones de Blender con los recorridos del visor.

La validación peatonal comprueba las superficies por las que pasan los 463 recorridos, excluye las carreteras interurbanas y mide en continuo la separación de cada par de personas que comparte recorrido. La distancia mínima registrada para ese grupo de pares fue 1,16 m. Las posiciones de Blender en los tiempos probados coincidieron con las del visor con un error máximo de 0,0002 m.

En `web`, `node scripts/check-model-precision.mjs` comprueba las cotas de acera, césped y senderos del Parque Central después de decodificar la malla comprimida.

## Visor

En `web`, sirve el proyecto en el puerto 4187 y ejecuta la prueba en Chrome.

```powershell
npm run dev -- --host 127.0.0.1 --port 4187
npx --package @playwright/cli playwright-cli -s=smarttraffic open http://127.0.0.1:4187/ --browser=chrome
npx --package @playwright/cli playwright-cli -s=smarttraffic run-code --filename=scripts/smoke.mjs
```

La prueba recorre los tres apartados y comprueba el zoom del mapa 2D y la rotación, el desplazamiento y el zoom en 3D. Comprueba el avance y la pausa de la caminata en 2D y 3D, la descarga de los tres GLB y la preferencia de movimiento reducido en una ventana de 390 × 844 px. Las capturas del visor se guardan en `output/playwright`.
