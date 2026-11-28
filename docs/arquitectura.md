# Arquitectura del prototipo

`scripts/world_data.py` construye una representación métrica en memoria. `scripts/generate_world.py` la convierte en mallas editables de Blender y archivos glTF. Los JSON y el SVG usan las mismas huellas, aristas y superficies de esa representación. El visor carga los JSON en 2D y utiliza los GLB en 3D.

## Sistema de coordenadas

El origen local `[0, 0, 0]` se encuentra entre ambas ciudades. Los ejes de datos y de Blender son X hacia el este, Y hacia el norte y Z hacia arriba. Una unidad equivale a un metro. glTF y Three.js usan el vector `[X, Z, -Y]`. En el SVG el plano usa `[X, -Y]`. El territorio es ficticio y sus coordenadas son cartesianas locales.

Con los parámetros por defecto, X cubre de −3 000 a +3 000 m e Y cubre de −1 250 a +1 250 m. Las calles perimetrales urbanas abarcan unos 1 920 × 1 980 m por ciudad. El corredor ocupa 2 000 m entre los accesos urbanos. Los límites de región y de la cuadrícula urbana se almacenan por separado en `regions.json`.

| Región | Distribución |
| --- | --- |
| `CITY_BARCELONA` | Cuadrícula achaflanada con patios, plazas, parques y una diagonal que divide manzanas y tramos en los cruces. |
| `CITY_MANHATTAN` | Cuadrícula rectangular de avenidas y calles, edificios de distinta altura, dos concentraciones de torres y parque central con lago. |
| `INTERURBAN_ZONE` | Lomas, bosques, senderos y dos calzadas de 7 m con mediana de 5,2 m y arcenes exteriores de 2 m. Los accesos transicionan hacia las avenidas urbanas. |

## Contrato de datos

| Archivo | Contenido |
| --- | --- |
| `world_metadata.json` | Versión, semilla, unidades, límites, dimensiones, accesos, cámaras y resultados del generador. |
| `regions.json` | Identificador, nombre, polígono, límites regionales y límites urbanos cuando corresponden. |
| `road_network.json` | Nodos con `id`, `region`, `coordinates`, `type`. Tramos con `id`, `region`, `start`, `end`, `geometry`, `polygon`, `length`, `width`, `lanes`, `type`, `name`, `direction` y `connections`. |
| `buildings.json` | Identificador, región y manzana, huella, cota base, pisos, altura nominal hasta la cubierta principal, superficie, tipo y color. Los remates de cubierta pueden superar la altura nominal. |
| `parks.json` | Identificador, región, manzana, nombre, tipo, área, contorno, senderos con anchura y agua. |
| `blocks.json` | Identificadores de manzana, región y contornos de las aceras de manzana. |
| `landscape.json` | Vértices XYZ, triángulos `[tono, a, b, c]`, paleta, posiciones y variantes de árbol, senderos y superficies auxiliares de la carretera. |

La geometría lineal de cada arista se ordena desde `start` hasta `end`. `direction=both` admite los dos recorridos. Los tramos `INT-E-*` apuntan hacia Manhattan y `INT-W-*` hacia Barcelona. `connections` enumera los tramos incidentes en ambos extremos. Para recorrer el grafo, aplica el sentido de cada arista. Los cruces y accesos se resuelven con IDs de nodo. La longitud se mide en 3D sobre la polilínea. Los carriles de la carretera se pueden derivar con desplazamientos laterales de ±1,75 m desde el eje de su propia calzada. Los accesos tienen dos ejes dirigidos que se reúnen en los portales urbanos.

## Escena, exportación y visor

El `.blend` conserva un objeto por edificio, vía, manzana y parque, con propiedades de identificación y categoría. Las veinte colecciones incluyen terreno, diferenciación por ciudad, calzadas, arcenes, mediana, conexiones, vegetación, iluminación y cámaras de referencia. Las texturas de fachadas se generan y empaquetan en la escena. Los árboles reutilizan cuatro mallas.

Los GLB agrupan mallas por región, tesela, capa y detalle. El modo 3D carga primero `world_overview.glb`, con cubierta simplificada y menos árboles. Al acercarse, carga la región relevante y sustituye su geometría general. La selección resuelve la posición del impacto WebGL sobre las huellas catastrales compartidas. Los modelos separados conservan las mismas transformaciones globales y pueden componerse con origen común. `EXT_meshopt_compression` reduce la geometría descargada y `EXT_mesh_gpu_instancing` representa árboles repetidos.

La calidad baja limita la resolución, desactiva las sombras y difiere el detalle hasta un acercamiento mayor. Media usa sombras de 1 024 píxeles y limita la densidad de píxeles a 1,35. Alta sube el límite a 1,85 y usa sombras de 2 048 píxeles. El visor renderiza bajo demanda, descarta objetos fuera del campo de visión y libera texturas, materiales y geometrías al cambiar de modelo. La escala 3D indica una estimación en el centro de la vista.

## Conexión con futuros sistemas

- **Catastro** puede importar regiones, manzanas, geometrías y fichas por identificador. Registra la semilla y la versión de la escena junto con los datos al almacenar referencias persistentes.
- **Semáforos** puede referenciar nodos y aristas incidentes. Sus fases, giros admitidos y conflictos necesitan su propio modelo.
- **Vehículos** puede recorrer el grafo dirigido y derivar sus líneas de carril a partir de las dimensiones viales. Las normas de circulación y el comportamiento dinámico quedan para una etapa posterior.
- **Vigilancia** puede asociar ubicaciones planificadas a coordenadas y tramos. **Centro de Control** puede consumir eventos de subsistemas futuros asociados a los mismos identificadores.

El escenario incluye exclusivamente geometría territorial, urbana, arquitectónica y natural. Las cámaras del `.blend` son puntos de vista para render y exploración.
