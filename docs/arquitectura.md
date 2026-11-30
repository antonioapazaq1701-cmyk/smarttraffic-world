# Arquitectura del prototipo

`scripts/world_data.py` construye una representación métrica en memoria. `scripts/generate_world.py` la convierte en mallas editables de Blender y archivos glTF. Los JSON y el SVG usan las mismas huellas, aristas y superficies de esa representación. El visor carga los JSON en 2D y utiliza los GLB en 3D.

## Sistema de coordenadas

El origen local `[0, 0, 0]` conserva la referencia entre Barcelona y Manhattan. Los ejes de datos y de Blender son X hacia el este, Y hacia el norte y Z hacia arriba. Una unidad equivale a un metro. glTF y Three.js usan `[X, Z, -Y]`. El SVG usa `[X, -Y]`. El territorio es ficticio y sus coordenadas son cartesianas locales.

Con los parámetros por defecto, X cubre de −3 000 a +3 000 m e Y de −3 990 a +1 250 m. Las cotas nominales urbanas son 8 m en Barcelona, 16 m en Manhattan y 23 m en Madrid. El relieve y las rasantes se interpolan entre zonas. La supermanzana del Camp Nou reúne cuatro manzanas y sustituye sus tramos interiores. Los estadios conservan sus IDs y referencian las calles perimetrales en `roadIds`.

| Región | Distribución |
| --- | --- |
| `CITY_BARCELONA` | Cuadrícula achaflanada con patios, plazas, parques, Avinguda Diagonal y campus del Camp Nou. |
| `CITY_MANHATTAN` | Cuadrícula rectangular de avenidas y calles, edificios de distinta altura, dos concentraciones de torres parque central con lago y tres manzanas de la Ciudad Universitaria UNA Puno. |
| `CITY_MADRID` | Anillos irregulares, avenidas radiales, tres glorietas, Parque del Retiro y Santiago Bernabéu. |
| `INTERURBAN_ZONE` | Lago Altoandino, dos montañas, río, túnel de doble tubo, puente y tres corredores. Cada corredor tiene dos calzadas de 7 m, mediana de 5,2 m y arcenes exteriores de 2 m. |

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
| `points_of_interest.json` | Huellas, cotas, geometrías de referencia y relaciones entre estadios, lago, río, montañas, puente, túnel, mirador, embarcaderos, islas y lanchas. |
| `traffic.json` | Catálogo, dimensiones, archivos GLB, circuitos dirigidos, geometría temporal, flota, colores y fases. |

La geometría lineal de cada arista se ordena desde `start` hasta `end`. `direction=both` admite los dos recorridos. Los tramos `INT-E-*` apuntan hacia Manhattan y `INT-W-*` hacia Barcelona. `connections` enumera los tramos incidentes en ambos extremos. Para recorrer el grafo, aplica el sentido de cada arista. Los cruces y accesos se resuelven con IDs de nodo. La longitud se mide en 3D sobre la polilínea. Los carriles de la carretera se pueden derivar con desplazamientos laterales de ±1,75 m desde el eje de su propia calzada. Los accesos tienen dos ejes dirigidos que se reúnen en los portales urbanos.

`world_metadata.json` relaciona los tres corredores con sus nodos extremos y tramos por sentido. `structureId` enlaza las aristas del puente y el túnel con sus fichas. Desde las tres ciudades se llega al lago y a la cumbre mediante el grafo. La geometría del túnel refina y abre la malla de terreno en los portales. El lago tiene dos embarcaderos, cinco lanchas estáticas, una isla rocosa con puente desde Madrid–Manhattan y siete plataformas de totora como interpretación ficticia de Los Uros.

Las fichas de equipamientos registran la manzana, las vías perimetrales y los accesos peatonales. Cada elemento de `structures` identifica un pabellón o cancha con su huella, función y altura. El campus relaciona sus tres fichas mediante `relatedIds`. El ramal `GEO-V-CUMBRE` parte del corredor Barcelona–Madrid y el acceso `GEO-V-DESVIO-ISLA` comparte un nodo con el corredor Manhattan–Madrid. En cada enlace se abre la mediana y un tramo bidireccional comunica las dos calzadas con el ramal.

### Circulación animada

`scripts/traffic.py` suaviza los giros, deriva el carril derecho según el sentido y reduce la velocidad en curvas. Cada circuito guarda `roadUses` dirigidos y pares `points[i]` y `times[i]`. Un punto contiene X, Y, Z y rumbo en radianes alrededor de Z. Para un vehículo, suma `phase` al tiempo del reloj y toma el módulo de `duration`. Los tiempos de los circuitos dividen el ciclo común de 360 s.

Las fases se reservan con una separación basada en las dimensiones del vehículo y la velocidad máxima entre muestras. Blender guarda acciones cíclicas editables. En web, `web/src/traffic.ts` conserva un reloj compartido entre vistas. El mapa dibuja los vehículos en un lienzo superpuesto y WebGL instancia las mallas del catálogo. En cada cuadro se agrupan por modelo los vehículos que entran en el campo de la cámara y se actualizan sus transformaciones en la GPU. Los modelos de flota se exportan en el origen de su sistema local con el frente hacia +X.

## Escena, exportación y visor

El `.blend` conserva objetos por edificio, vía, manzana, parque y estructura modelada, con sus propiedades de identificación. Las colecciones agrupan ciudades, calzadas, accesos escénicos, puntos de interés, flota, vegetación y cámaras. Las texturas se empaquetan en la escena y los árboles reutilizan cuatro mallas.

Los GLB agrupan mallas por región, tesela, capa y detalle. El modo 3D carga primero `world_overview.glb`, con cubierta simplificada y menos árboles. Al acercarse, carga la región relevante y sustituye su geometría general. La selección resuelve la posición del impacto WebGL sobre las huellas catastrales compartidas. Los modelos separados conservan las mismas transformaciones globales y pueden componerse con origen común. `EXT_meshopt_compression` reduce la geometría descargada y `EXT_mesh_gpu_instancing` representa árboles repetidos.

La calidad baja limita la resolución, desactiva las sombras y difiere el detalle hasta un acercamiento mayor. Media usa sombras de 1 024 píxeles y limita la densidad de píxeles a 1,35. Alta sube el límite a 1,85 y usa sombras de 2 048 píxeles. El visor renderiza bajo demanda, descarta objetos fuera del campo de visión y libera texturas, materiales y geometrías al cambiar de modelo. La escala 3D indica una estimación en el centro de la vista.

## Conexión con futuros sistemas

- **Catastro** puede importar regiones, manzanas, geometrías y fichas por identificador. Registra la semilla y la versión de la escena junto con los datos al almacenar referencias persistentes.
- **Semáforos** puede referenciar nodos y aristas incidentes. Sus fases, giros admitidos y conflictos necesitan su propio modelo.
- **Vehículos** puede importar modelos, dimensiones, circuitos precalculados y posiciones de la flota. Los futuros sistemas pueden sustituir el reloj de demostración por su propio motor y conservar la misma representación visual.
- **Vigilancia** puede asociar ubicaciones planificadas a coordenadas y tramos. **Centro de Control** puede consumir eventos de subsistemas futuros asociados a los mismos identificadores.

Los estadios son interpretaciones de referencia. El Camp Nou toma el graderío en cuenco como rasgo principal y el Bernabéu usa una envolvente metálica con anillos horizontales. [Espai Barça](https://espaibarca.fcbarcelona.com/en/spaces/future-spotify-camp-nou) · [Bernabéu](https://bernabeu.realmadrid.com/en-US/news/bernabeu-documentary)
