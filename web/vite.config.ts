import { defineConfig, type Plugin } from 'vite';
import { cp, mkdir, readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';

const root = fileURLToPath(new URL('..', import.meta.url));
const dist = fileURLToPath(new URL('./dist/', import.meta.url));
const files = {
  datasets: 'data',
  models: 'assets/models',
};

function territorialAssets(): Plugin {
  return {
    name: 'smarttraffic-territorial-assets',
    configureServer(server) {
      server.middlewares.use(async (req, res, next) => {
        const pathname = req.url?.split('?')[0] ?? '';
        const match = pathname.match(/^\/(datasets|models)\/([a-z0-9_]+\.(?:json|glb))$/);
        if (!match) return next();
        const [, type, name] = match;
        try {
          const contents = await readFile(resolve(root, files[type as keyof typeof files], name));
          res.setHeader('Content-Type', type === 'models' ? 'model/gltf-binary' : 'application/json; charset=utf-8');
          res.end(contents);
        } catch {
          res.statusCode = 404;
          res.end('Recurso territorial no disponible');
        }
      });
    },
    async closeBundle() {
      await Promise.all(Object.entries(files).map(async ([publicName, origin]) => {
        const target = resolve(dist, publicName);
        await mkdir(dirname(target), { recursive: true });
        await cp(resolve(root, origin), target, { recursive: true });
      }));
    },
  };
}

export default defineConfig({ base: './', plugins: [territorialAssets()] });
