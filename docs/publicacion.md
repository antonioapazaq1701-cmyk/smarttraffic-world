# Publicar el visor

GitHub Pages aloja el visor estático y sus archivos GLB desde el mismo repositorio del código. El flujo de [`pages.yml`](../.github/workflows/pages.yml) compila el proyecto en Node.js 24 y sube `web/dist`. Si usas otro alojamiento estático, publica ese mismo directorio. Vite genera las rutas de los recursos con base relativa para admitir subdirectorios.

## Configurar GitHub Pages en otra cuenta

1. Crea un repositorio público vacío y sube `main` con la carpeta del proyecto completa. Conserva `data/` y `assets/models/` en Git.
2. En **Settings → Pages → Build and deployment → Source** selecciona **GitHub Actions**. En **Actions** habilita los flujos cuando GitHub lo solicite.
3. Abre el flujo **Publicar visor SmartTraffic**, pulsa **Run workflow** y selecciona `main`. Los cambios posteriores en `main` lo ejecutan automáticamente.
4. Una vez que el trabajo `deploy` aparezca en verde, abre el enlace del entorno `github-pages`. Comprueba que se abre el mapa inicial, que la app descarga `datasets/world_metadata.json` y que al cambiar a 3D descarga `models/world.glb`. Abre los catálogos y verifica que cargan `models/vehicles.glb` y `models/road_equipment.glb`.

[Documentación de GitHub Pages y flujos de despliegue](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
