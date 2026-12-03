async page => {
  const failures = [], models = new Set();
  page.on('pageerror', error => failures.push(error.message));
  page.on('response', response => {
    const path = new URL(response.url()).pathname;
    if (response.status() >= 400) failures.push(`${response.status()} ${path}`);
    if (response.ok() && path.endsWith('.glb')) models.add(path.split('/').pop());
  });
  const url = page.url();
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.reload();
  const nav = page.getByRole('navigation', { name: 'Apartados de SmartTraffic' });
  const main = page.getByRole('main');
  if (await nav.getByRole('button').count() !== 3) throw new Error('Se esperaban tres apartados.');
  const map = page.getByLabel('Mapa catastral interactivo');
  await map.waitFor();
  await page.waitForFunction(() => (document.querySelector('main canvas')?.width ?? 0) > 500);
  const pause = main.getByRole('button', { name: 'Pausar peatones' });
  const resume = main.getByRole('button', { name: 'Reanudar peatones' });
  await pause.waitFor();
  const overlay = page.locator('.walkers-2d');
  const stamp = () => overlay.evaluate(canvas => canvas.toDataURL());
  const before = await stamp();
  await page.waitForTimeout(520);
  if (before === await stamp()) throw new Error('Los peatones 2D no se desplazaron.');
  await pause.click();
  await resume.waitFor();
  const frozen = await stamp();
  await page.waitForTimeout(310);
  if (frozen !== await stamp()) throw new Error('La pausa no detuvo la caminata en 2D.');
  const plain = await map.screenshot();
  await main.getByRole('button', { name: 'Acercar', exact: true }).click();
  await page.waitForTimeout(280);
  if (plain.equals(await map.screenshot())) throw new Error('El zoom 2D no cambió la vista.');
  await main.getByRole('button', { name: 'Restablecer encuadre' }).click();
  await page.waitForTimeout(550);
  await page.screenshot({ path: '../output/playwright/mapa_general_2d.png' });

  await main.getByRole('button', { name: '3D', exact: true }).click();
  for (const [label,file] of [
    ['Mapa general','mapa_general_3d'],
    ['Catálogo de vehículos','catalogo_vehiculos'],
    ['Catálogo de semáforos y señalización','catalogo_equipo_vial'],
  ]) {
    if (label !== 'Mapa general') await nav.getByRole('button', { name: label, exact: true }).click();
    const canvas = main.getByLabel('Explorar escena 3D');
    await canvas.waitFor({ timeout: 45000 });
    await page.waitForTimeout(400);
    if (await main.getByRole('combobox').count()) throw new Error('El visor conservó los selectores.');
    if (label === 'Mapa general') {
      await resume.waitFor();
      const ready = await canvas.screenshot();
      await page.waitForTimeout(525);
      if (!ready.equals(await canvas.screenshot())) throw new Error('La pausa no se conservó al entrar a 3D.');
      await resume.click();
      await page.waitForTimeout(1050);
      if (ready.equals(await canvas.screenshot())) throw new Error('Los peatones 3D no se desplazaron.');
      await pause.click();
      await resume.waitFor();
      await page.waitForTimeout(240);
    } else if (await main.locator('.walk-controls').count()) {
      throw new Error('El control peatonal apareció en un catálogo.');
    }
    const start = await canvas.screenshot();
    const bounds = await canvas.boundingBox();
    const x = bounds.x + bounds.width*.57, y = bounds.y + bounds.height*.55;
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x+154,y-63,{steps:12});
    await page.mouse.up();
    await page.waitForTimeout(350);
    const orbited = await canvas.screenshot();
    if (start.equals(orbited)) throw new Error(`La órbita no se aplicó en ${label}`);
    await page.mouse.down({button:'right'});
    await page.mouse.move(x+57,y+9,{steps:8});
    await page.mouse.up({button:'right'});
    await page.waitForTimeout(350);
    const panned = await canvas.screenshot();
    if (orbited.equals(panned)) throw new Error(`El desplazamiento no se aplicó en ${label}`);
    await main.getByRole('button', { name: 'Acercar', exact: true }).click();
    await page.waitForTimeout(200);
    if (panned.equals(await canvas.screenshot())) throw new Error(`El zoom no se aplicó en ${label}`);
    await main.getByRole('button', { name: 'Restablecer encuadre' }).click();
    await page.waitForTimeout(300);
    await page.screenshot({ path: `../output/playwright/${file}.png` });
  }
  const mobile = await page.context().newPage();
  mobile.on('pageerror', error => failures.push(error.message));
  await mobile.setViewportSize({width:390,height:844});
  await mobile.emulateMedia({ reducedMotion: 'reduce' });
  await mobile.goto(url);
  await mobile.getByLabel('Mapa catastral interactivo').waitFor();
  await mobile.getByRole('button',{name:'Reanudar peatones'}).waitFor();
  if (await mobile.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error('Desborde horizontal en el mapa móvil.');
  await mobile.getByRole('button',{name:'Catálogo de semáforos y señalización',exact:true}).click();
  await mobile.getByLabel('Explorar escena 3D').waitFor({timeout:45000});
  if (await mobile.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error('Desborde horizontal en el catálogo móvil.');
  await mobile.screenshot({path:'../output/playwright/catalogo_movil.png'});
  await mobile.close();
  const files = [...models].sort();
  if (files.join(',') !== 'road_equipment.glb,vehicles.glb,world.glb') throw new Error(`Modelos observados: ${files.join(', ')}`);
  if (failures.length) throw new Error(failures.join('\n'));
  return { url, sections: 3, models: files, navigation: 'orbit, pan, zoom', pedestrians: '2D and 3D, motion and pause', mobile: '390 × 844, reduced motion' };
}
