// ---------- Воркер: уся статична підготовка світу поза головним потоком ----------
function buildStatic(seed, progress) {
  const world = generateWorld(seed, (f, t) => progress(f * 0.8, t));
  world.trees = sortTriplets(world.trees); world.rocks = sortTriplets(world.rocks);
  progress(0.82, "Інтер'єри...");
  const interiors = buildAllInteriors(world);
  progress(0.88, "Лут надворі...");
  const outdoor = buildOutdoor(world);
  progress(0.92, "Колізії...");
  const geo = new Geo(world, interiors, outdoor, null);
  const spawn = findPlayerSpawn(geo, world);
  progress(0.96, "Зомбі...");
  const zspawn = spawnZombies(geo, world, spawn);
  progress(0.98, "Мапа...");
  const mapImg = renderMap(world, 2);
  progress(1, "Готово");
  return { world, interiors, outdoor, wall: geo.wall, obst: geo.obst, n1: geo.n1, spawn, zspawn, mapImg };
}
if (typeof window === "undefined" && typeof self !== "undefined" && typeof importScripts === "function") {
  self.onmessage = (e) => {
    try {
      const d = buildStatic(e.data.seed, (f, t) => self.postMessage({ type: "progress", f, t }));
      const tr = [d.wall.buffer, d.obst.buffer, d.mapImg.buffer, d.world.biome.buffer, d.world.roads.buffer, d.world.trees.buffer, d.world.rocks.buffer];
      self.postMessage({ type: "done", data: d }, tr);
    } catch (err) { self.postMessage({ type: "error", message: String(err && err.stack || err) }); }
  };
}
