# Arquitectura del prototipo

`scripts/world_data.py` construye una representación métrica en memoria. `scripts/generate_world.py` la convierte en mallas editables de Blender y archivos glTF. Los JSON y el SVG usan las mismas huellas, aristas y superficies de esa representación. El visor carga los JSON en 2D y utiliza los GLB en 3D.

## Sistema de coordenadas

El origen local `[0, 0, 0]` conserva la referencia entre Barcelona y Manhattan. Los ejes de datos y de Blender son X hacia el este, Y hacia el norte y Z hacia arriba. Una unidad equivale a un metro. glTF y Three.js usan `[X, Z, -Y]`. El SVG usa `[X, -Y]`. El territorio es ficticio y sus coordenadas son cartesianas locales.

Con los parámetros por defecto, X cubre de −3 000 a +3 000 m e Y de −3 990 a +1 250 m. Las cotas nominales urbanas son 8 m en Barcelona, 16 m en Manhattan y 23 m en Madrid. El relieve y las rasantes se interpolan entre zonas. La supermanzana del Camp Nou reúne cuatro manzanas y sustituye sus tramos interiores. Los estadios conservan sus IDs y referencian las calles perimetrales en `roadIds`.

| Región | Distribución |
| --- | --- |
| `CITY_BARCELONA` | Cuadrícula achaflanada con patios, plazas, parques, Avinguda Diagonal y campus del Camp Nou. |
| `CITY_MANHATTAN` | Cuadrícula rectangular de avenidas y calles, edificios de distinta altura, dos concentraciones de torres, parque central con lago y tres manzanas de la Ciudad Universitaria UNA Puno. |
| `CITY_MADRID` | Anillos irregulares, avenidas radiales, tres glorietas, Parque del Retiro y Santiago Bernabéu. |
| `INTERURBAN_ZONE` | Lago Altoandino, dos montañas, río, túnel de doble tubo, puente y tres corredores. Cada corredor tiene dos calzadas de 7 m, mediana de 5,2 m y arcenes exteriores de 2 m. |

## Contrato de datos

| Archivo | Contenido |
| --- | --- |
| `world_metadata.json` | Versión, semilla, unidades, límites, dimensiones, encuadre general, rótulos y resultados del generador. |
| `regions.json` | Identificador, nombre, polígono, límites regionales y límites urbanos cuando corresponden. |
| `road_network.json` | Nodos con `id`, `region`, `coordinates`, `type`. Tramos con `id`, `region`, `start`, `end`, `geometry`, `polygon`, `length`, `width`, `lanes`, `type`, `name`, `direction` y `connections`. |
| `buildings.json` | Identificador, región y manzana, huella, cota base, pisos, altura nominal hasta la cubierta principal, superficie, tipo y color. Los remates de cubierta pueden superar la altura nominal. |
| `parks.json` | Identificador, región, manzana, nombre, tipo, área, contorno, senderos con anchura y agua. |
| `blocks.json` | Identificadores de manzana, región y contornos de las aceras de manzana. |
| `pedestrians.json` | Recorridos cerrados, tiempos, orientación, fases, modelos y variaciones de 1.800 peatones. |
| `landscape.json` | Vértices XYZ, triángulos `[tono, a, b, c]`, paleta, posiciones y variantes de árbol, senderos y superficies auxiliares de la carretera. |
| `points_of_interest.json` | Huellas, cotas, geometrías de referencia y relaciones entre estadios, lago, río, montañas, puente, túnel, mirador, embarcaderos, islas y lanchas. |

La geometría lineal de cada arista se ordena desde `start` hasta `end`. `direction=both` admite los dos recorridos. Los tramos `INT-E-*` apuntan hacia Manhattan y `INT-W-*` hacia Barcelona. `connections` enumera los tramos incidentes en ambos extremos. Para recorrer el grafo, aplica el sentido de cada arista. Los cruces y accesos se resuelven con IDs de nodo. La longitud se mide en 3D sobre la polilínea. Los carriles de la carretera se pueden derivar con desplazamientos laterales de ±1,75 m desde el eje de su propia calzada. Los accesos tienen dos ejes dirigidos que se reúnen en los portales urbanos.

`world_metadata.json` relaciona los tres corredores con sus nodos extremos y tramos por sentido. `structureId` enlaza las aristas del puente y el túnel con sus fichas. Desde las tres ciudades se llega al lago y a la cumbre mediante el grafo. La geometría del túnel refina y abre la malla de terreno en los portales. El lago tiene dos embarcaderos, una isla rocosa con puente desde Madrid–Manhattan y siete plataformas de totora como interpretación ficticia de Los Uros. El catálogo de vehículos reutiliza los identificadores de las cinco lanchas del prototipo anterior.

Las fichas de equipamientos registran la manzana, las vías perimetrales y los accesos peatonales. Cada elemento de `structures` identifica un pabellón o cancha con su huella, función y altura. El campus relaciona sus tres fichas mediante `relatedIds`. El ramal `GEO-V-CUMBRE` parte del corredor Barcelona–Madrid y el acceso `GEO-V-DESVIO-ISLA` comparte un nodo con el corredor Manhattan–Madrid. En cada enlace se abre la mediana y un tramo bidireccional comunica las dos calzadas con el ramal.

## Escenas y modelos web

Cada archivo Blender contiene una escena en metros. El mapa conserva objetos identificados por vía, parcela, edificio, parque y estructura. El visor utiliza los JSON para trazar el mapa 2D. El GLB del territorio agrupa las mallas por región, capa y tesela y reutiliza cuatro geometrías de árbol mediante `EXT_mesh_gpu_instancing`. Los tres GLB usan compresión `EXT_meshopt_compression`.

En cada catálogo, el objeto raíz lleva `asset_id` y `label`. Los modelos de vehículos también guardan `dimensions_m`, con el frente hacia +X y la cota de apoyo en Z = 0 del objeto raíz. Las ruedas giran sobre su eje local Y. Las hélices tienen un pivote en su eje y la caja del semirremolque tiene un pivote en el punto de enganche. Las lentes de cada semáforo llevan `component = signal_light` y un material de emisión propio, editable en Blender.

El visor carga un solo GLB por apartado y libera los recursos al cambiar de modelo. El encuadre inicial abarca todo el contenido y los controles permiten orbitar, desplazar y acercar la cámara.

## Caminata peatonal

`scripts/pedestrians.py` deriva 463 recorridos de aceras, senderos y superficies públicas existentes. Los recorridos más largos enlazan manzanas mediante cruces urbanos y reservan separación entre personas. Se excluyen las calzadas, arcenes y enlaces interurbanos. En el puente de la Isla del Sol se usa la franja lateral de la plataforma. Los recorridos tienen giros suavizados y velocidades de paseo. Las figuras comparten mallas en Blender e instancias en WebGL. El mapa 2D redibuja solo la capa de peatones mientras caminan.

`data/pedestrians.json` registra cada ruta con ID, puntos XYZ, rumbo y segundos desde el inicio del recorrido. Cada peatón tiene un ID, un desfase de inicio, una apariencia y una escala. Blender guarda una acción de recorrido por peatón y reutiliza las poses de marcha. El visor interpola el mismo recorrido con un reloj compartido entre 2D y 3D. La preferencia de movimiento reducido abre el mapa con la caminata pausada.

## Conexión con futuros sistemas

- **Catastro** puede importar regiones, manzanas, geometrías y fichas por identificador. Registra la semilla y la versión de la escena junto con los datos al almacenar referencias persistentes.
- **Semáforos** puede referenciar nodos y aristas incidentes. Sus fases, giros admitidos y conflictos necesitan su propio modelo.
- **Vehículos** puede importar las mallas y dimensiones del catálogo y animar los objetos móviles de cada vehículo. El commit de la versión 4 conserva los circuitos y acciones de la demostración anterior.
- **Vigilancia** puede asociar ubicaciones planificadas a coordenadas y tramos. **Centro de Control** puede consumir eventos de subsistemas futuros asociados a los mismos identificadores.

Los estadios son interpretaciones de referencia. El Camp Nou toma el graderío en cuenco como rasgo principal y el Bernabéu usa una envolvente metálica con anillos horizontales. [Espai Barça](https://espaibarca.fcbarcelona.com/en/spaces/future-spotify-camp-nou) · [Bernabéu](https://bernabeu.realmadrid.com/en-US/news/bernabeu-documentary)
