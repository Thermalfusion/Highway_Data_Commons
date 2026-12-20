// Linked crashes are read from the table on the page, everything else from data/map_data.js
(() => {
  const real = (p) => [p[0] / 1e5, p[1] / 1e5];
  const map = L.map("map", { preferCanvas: true, scrollWheelZoom: false, minZoom: 6, maxZoom: 18 });
  map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    opacity: 0.55,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  const outline = L.polygon(
    MAP_DATA.outline.map((r) => r.map(real)),
    { color: "#12305a", weight: 1.5, fill: false, interactive: false },
  ).addTo(map);
  map.fitBounds(outline.getBounds(), { padding: [8, 8] });
  map.on("focus click", () => map.scrollWheelZoom.enable());
  map.on("blur", () => map.scrollWheelZoom.disable());

  const size = () => Math.max(1, Math.min(7, (map.getZoom() - 5) * 0.55));
  const dots = (points, color, opacity) =>
    L.layerGroup(
      points.map((p) =>
        L.circleMarker(real(p), {
          radius: size(),
          stroke: false,
          fillColor: color,
          fillOpacity: opacity,
          interactive: false,
        }),
      ),
    );
  const bridges = dots(MAP_DATA.bridges, "#2a5fa5", 0.55),
    other = dots(MAP_DATA.unlinked, "#5d6775", 0.8);
  const linked = L.layerGroup();

  for (const row of document.querySelectorAll("#links tbody tr")) {
    const at = row.dataset.crash.split(",").map(Number),
      bridge = row.dataset.bridge.split(",").map(Number);
    const [county, road, name, meters] = [...row.cells].map((c) => c.textContent);
    const box = document.createElement("div");
    for (const [k, v] of [
      ["County", county],
      ["Crash road", road],
      ["Nearest bridge", name],
      ["Distance", meters + " meters"],
    ]) {
      const p = document.createElement("p"),
        b = document.createElement("b");
      b.textContent = k + ": ";
      p.append(b, v);
      box.append(p);
    }
    L.polyline([at, bridge], { color: "#1b2430", weight: 2, interactive: false }).addTo(linked);
    const dot = L.circleMarker(at, {
      radius: 6,
      color: "#fff",
      weight: 1.5,
      fillColor: "#c2570c",
      fillOpacity: 1,
    })
      .bindPopup(box)
      .addTo(linked);
    row.querySelector("button").onclick = () => {
      document.getElementById("show-linked").checked = true;
      linked.addTo(map);
      document.getElementById("map").scrollIntoView({ block: "center" });
      map.setView(at, 17, { animate: false });
      dot.openPopup();
      map.getContainer().focus({ preventScroll: true });
    };
  }
  const front = () => linked.eachLayer((l) => map.hasLayer(l) && l.bringToFront());
  const toggle = (id, layer) => {
    const box = document.getElementById(id),
      set = () => {
        box.checked ? layer.addTo(map) : layer.remove();
        front();
      };
    box.onchange = set;
    set();
  };
  toggle("show-bridges", bridges);
  toggle("show-other", other);
  toggle("show-linked", linked);
  map.on("zoomend", () => {
    for (const g of [bridges, other]) g.eachLayer((l) => l.setRadius(size()));
  });
})();
