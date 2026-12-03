# SmartTraffic

Catastro urbano e interurbano en un territorio ficticio de 6 km × 5,24 km. Barcelona, Manhattan y Madrid se conectan por tres corredores de doble calzada alrededor del Lago Altoandino.

[Abrir SmartTraffic en GitHub Pages](https://antonioapazaq1701-cmyk.github.io/smarttraffic-world/)

![Territorio de SmartTraffic](renders/world.png)

## Escenas editables y visor

| Apartado | Blender | Modelo web |
| --- | --- | --- |
| Mapa general | [SmartTraffic_World.blend](blender/SmartTraffic_World.blend) | [world.glb](assets/models/world.glb) |
| Catálogo de vehículos | [SmartTraffic_Vehicles.blend](blender/SmartTraffic_Vehicles.blend) | [vehicles.glb](assets/models/vehicles.glb) |
| Catálogo de semáforos y señalización | [SmartTraffic_RoadEquipment.blend](blender/SmartTraffic_RoadEquipment.blend) | [road_equipment.glb](assets/models/road_equipment.glb) |

El mapa general conserva las tres ciudades, el campus UNA Puno, los estadios, el lago, la Isla del Sol y los accesos al mirador y al túnel. Se puede recorrer en 2D y 3D. Los dos catálogos se exploran en 3D y usan colecciones y rótulos para identificar cada pieza.

En el mapa caminan 1.800 peatones por aceras, cruces urbanos, los 42 parques y plazas, recintos públicos y paseos. El contador permite pausar y reanudar la caminata en 2D y 3D. Los mismos recorridos se pueden reproducir en la línea de tiempo de Blender.

El catálogo de vehículos incluye 22 modelos en escala métrica. Las ruedas, hélices y caja del semirremolque son objetos separados con pivotes de referencia. El catálogo vial reúne 39 piezas, incluidos 10 semáforos con 24 lentes independientes. Sus luces, postes, paneles y símbolos son modelos estáticos inspirados en el manual peruano. [Manual de Dispositivos de Control de Tránsito Automotor del MTC](https://www.gob.pe/institucion/mtc/normas-legales/6150395-26-2024-mtc-18)

## Ejecutar y regenerar

El visor usa Node.js 24, React, Vite y Three.js. Ejecuta los siguientes comandos desde la raíz del repositorio.

```powershell
cd web
npm ci
npm run dev
```

Desde la raíz, Blender 5.3 genera los archivos editables, GLB y renders.

```powershell
blender -b --factory-startup --python-exit-code 1 --python scripts/generate_world.py
blender -b --factory-startup --python-exit-code 1 --python scripts/generate_catalogs.py
```

Ambos generadores aceptan `-- --skip-renders`. Puedes regenerar solo los datos territoriales con `python scripts/generate_world.py --data-only`.

- [Arquitectura y contrato de datos](docs/arquitectura.md)
- [Verificación de archivos y visor](docs/validacion.md)
- [Publicación en GitHub Pages](docs/publicacion.md)
