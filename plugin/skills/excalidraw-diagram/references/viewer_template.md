# The HTML viewer page

Write `<name>.html` as the page below with three substitutions, made in these
places and nowhere else:

- `__TITLE__` (two places): the diagram's basename. Keep it plain: letters, digits,
  spaces, `-` and `_`. It lands in HTML text.
- `__LANG__` (one place): the language code of the diagram's text, such as `en` or `ro`.
- `__SCENE__` (one place): the exact JSON you wrote to `<name>.excalidraw`, with every
  `</` replaced by `<\/`. JSON reads `<\/` as `</`, and the page cannot be cut short by
  a label that spells `</script>`.

The page is self-contained: a short script in it draws the embedded scene as SVG. It
opens at the scene's full width, from the top, never above 100 %. The wheel, a pinch, a
double-click and the buttons zoom, and a drag pans. It loads nothing, sends nothing, stores nothing
and works offline. The keys `+`, `-` and `0` zoom; no other key does anything. It draws what this skill writes
(rectangles, ellipses, diamonds, arrows, lines and text) in clean strokes, without the
hand-drawn wobble. To edit the diagram, open `<name>.excalidraw` in the Excalidraw editor.

```html
<!DOCTYPE html>
<html lang="__LANG__">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>__TITLE__ — Excalidraw</title>
<style>
  html,body{margin:0;height:100%;font-family:ui-sans-serif,system-ui,sans-serif;background:#fff}
  #bar{display:flex;gap:.5rem;align-items:center;padding:.5rem .75rem;height:32px;
       border-bottom:1px solid #e9ecef;background:#fafafa}
  #bar b{font-size:.95rem;color:#1e1e1e}
  #bar small{color:#868e96}
  #bar .sp{flex:1}
  #bar button{font:inherit;font-size:.85rem;padding:.2rem .6rem;border:1px solid #ced4da;
       border-radius:6px;background:#fff;cursor:pointer;white-space:nowrap}
  #bar button:hover{background:#f1f3f5}
  #zl{min-width:3.2rem;text-align:center;font-size:.85rem}
  #app{position:absolute;top:49px;left:0;right:0;bottom:0;overflow:hidden;touch-action:none;cursor:grab}
  #app svg{width:100%;height:100%;display:block;user-select:none;-webkit-user-select:none}
  @media (max-width:800px){#bar small{display:none}}
</style>
</head>
<body>
<div id="bar">
  <b>__TITLE__</b><small>· read-only view: wheel zooms, drag pans</small><span class="sp"></span>
  <button id="zout" aria-label="Zoom out">−</button><span id="zl"></span>
  <button id="zin" aria-label="Zoom in">+</button>
  <button id="z100">100 %</button><button id="zwidth">Fit width</button><button id="zfit">Whole scene</button>
</div>
<div id="app"><svg preserveAspectRatio="xMidYMid meet"></svg></div>
<script>
const SCENE = __SCENE__;
const svg = document.querySelector("#app svg"), NS = svg.namespaceURI;
const FONTS = {1: "Virgil, 'Segoe Print', 'Comic Sans MS', cursive",
               2: "Helvetica, Arial, sans-serif",
               3: "'Cascadia Code', Consolas, monospace"};
function node(tag, attrs, parent){
  const n = document.createElementNS(NS, tag);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  parent.appendChild(n);
  return n;
}
function paint(e){
  return {stroke: e.strokeColor || "#1e1e1e", "stroke-width": e.strokeWidth || 2,
          fill: !e.backgroundColor || e.backgroundColor === "transparent" ? "none" : e.backgroundColor,
          "stroke-dasharray": e.strokeStyle === "dashed" ? "8 6" : e.strokeStyle === "dotted" ? "2 4" : "none",
          "stroke-linejoin": "round", "stroke-linecap": "round", opacity: (e.opacity ?? 100) / 100};
}
function head(g, e, tip, from){
  const a = Math.atan2(tip[1] - from[1], tip[0] - from[0]), L = 12, spread = 0.45;
  const p = d => [tip[0] - L * Math.cos(a + d), tip[1] - L * Math.sin(a + d)];
  const [l, r] = [p(spread), p(-spread)];
  node("path", Object.assign(paint(e), {fill: "none", "stroke-dasharray": "none",
       d: "M" + l + " L" + tip + " L" + r}), g);
}
function draw(svg, e){
  const {x, y, width: w, height: h} = e, a = paint(e);
  if (e.type === "rectangle" || e.type === "frame") {
    const r = e.roundness ? Math.min(16, w / 4, h / 4) : 0;
    node("rect", Object.assign(a, {x, y, width: w, height: h, rx: r}), svg);
  } else if (e.type === "ellipse") {
    node("ellipse", Object.assign(a, {cx: x + w / 2, cy: y + h / 2, rx: w / 2, ry: h / 2}), svg);
  } else if (e.type === "diamond") {
    node("polygon", Object.assign(a, {points:
      [[x + w / 2, y], [x + w, y + h / 2], [x + w / 2, y + h], [x, y + h / 2]].join(" ")}), svg);
  } else if (e.type === "arrow" || e.type === "line") {
    const pts = e.points.map(p => [x + p[0], y + p[1]]);
    node("polyline", Object.assign(a, {fill: "none", points: pts.join(" ")}), svg);
    const n = pts.length;
    if (e.endArrowhead) head(svg, e, pts[n - 1], pts[n - 2]);
    if (e.startArrowhead) head(svg, e, pts[0], pts[1]);
  } else if (e.type === "text") {
    const box = byId[e.containerId];
    if (box && box.type === "arrow")
      node("rect", {x: x - 4, y, width: w + 8, height: h, fill: bg}, svg);
    const fs = e.fontSize || 20, lh = fs * (e.lineHeight || 1.25);
    const al = e.textAlign || "left";
    const tx = al === "center" ? x + w / 2 : al === "right" ? x + w : x;
    const t = node("text", {fill: e.strokeColor || "#1e1e1e", "font-size": fs,
      "font-family": FONTS[e.fontFamily] || FONTS[2], opacity: (e.opacity ?? 100) / 100,
      "text-anchor": al === "center" ? "middle" : al === "right" ? "end" : "start"}, svg);
    e.text.split("\n").forEach(function(line, i){
      const s = node("tspan", {x: tx, y: y + i * lh + lh / 2, "dominant-baseline": "central"}, t);
      s.textContent = line;
    });
  }
}
const live = SCENE.elements.filter(e => !e.isDeleted);
let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
for (const e of live) {
  const pts = e.points ? e.points.map(p => [e.x + p[0], e.y + p[1]])
                       : [[e.x, e.y], [e.x + e.width, e.y + e.height]];
  for (const [px, py] of pts) {
    x0 = Math.min(x0, px); y0 = Math.min(y0, py); x1 = Math.max(x1, px); y1 = Math.max(y1, py);
  }
}
const pad = 24, app = document.getElementById("app");
const bg = (SCENE.appState && SCENE.appState.viewBackgroundColor) || "#fff";
const byId = {};
for (const e of live) byId[e.id] = e;
app.style.background = bg;
for (const e of live) draw(svg, e);

// The view: `scale` is screen pixels per scene unit, (vx, vy) the scene point at the top left.
const W0 = x1 - x0 + 2 * pad, H0 = y1 - y0 + 2 * pad;
let scale = 1, vx = 0, vy = 0;
const fitScale = () => Math.min(1, app.clientWidth / W0, app.clientHeight / H0);
function apply(){
  svg.setAttribute("viewBox", [vx, vy, app.clientWidth / scale, app.clientHeight / scale].join(" "));
  document.getElementById("zl").textContent = Math.round(scale * 100) + " %";
}
function show(s){                 // the scene centred, or from its top when it is taller than the window
  scale = s;
  vx = x0 - pad + (W0 - app.clientWidth / s) / 2;
  vy = y0 - pad + Math.min(0, (H0 - app.clientHeight / s) / 2);
  apply();
}
const fitWidth = () => show(Math.min(1, app.clientWidth / W0));
const fitAll = () => show(fitScale());
function zoom(factor, px, py){    // the scene point under (px, py) stays under it
  const r = app.getBoundingClientRect();
  const dx = px === undefined ? r.width / 2 : px - r.left, dy = py === undefined ? r.height / 2 : py - r.top;
  const s = Math.min(4, Math.max(Math.min(0.1, fitScale()), scale * factor));
  vx += dx / scale - dx / s; vy += dy / scale - dy / s; scale = s;
  apply();
}
const held = new Map();           // the pointers down on the scene: one pans, two pinch
app.addEventListener("pointerdown", ev => {
  if (ev.button) return;
  held.set(ev.pointerId, [ev.clientX, ev.clientY]);
  app.setPointerCapture(ev.pointerId); app.style.cursor = "grabbing";
});
app.addEventListener("pointermove", ev => {
  const was = held.get(ev.pointerId), now = [ev.clientX, ev.clientY];
  if (!was) return;
  held.set(ev.pointerId, now);
  if (held.size === 1) {
    vx -= (now[0] - was[0]) / scale; vy -= (now[1] - was[1]) / scale; apply();
  } else {
    const other = [...held].find(h => h[0] !== ev.pointerId)[1];
    const gap = p => Math.max(1, Math.hypot(p[0] - other[0], p[1] - other[1]));
    zoom(gap(now) / gap(was), (now[0] + other[0]) / 2, (now[1] + other[1]) / 2);
  }
});
for (const end of ["pointerup", "pointercancel"])
  app.addEventListener(end, ev => { held.delete(ev.pointerId); if (!held.size) app.style.cursor = "grab"; });
app.addEventListener("wheel", ev => {
  ev.preventDefault();
  zoom(Math.exp(-ev.deltaY * (ev.deltaMode ? 30 : 1) * 0.0015), ev.clientX, ev.clientY);
}, {passive: false});
app.addEventListener("dblclick", ev => zoom(2, ev.clientX, ev.clientY));
document.getElementById("zin").onclick = () => zoom(1.25);
document.getElementById("zout").onclick = () => zoom(0.8);
document.getElementById("z100").onclick = () => zoom(1 / scale);
document.getElementById("zwidth").onclick = fitWidth;
document.getElementById("zfit").onclick = fitAll;
document.addEventListener("keydown", ev => {
  if (ev.ctrlKey || ev.metaKey || ev.altKey) return;   // Ctrl + stays the browser's own zoom
  if (ev.key === "+" || ev.key === "=") zoom(1.25);
  else if (ev.key === "-") zoom(0.8);
  else if (ev.key === "0") fitAll();
});
window.addEventListener("resize", apply);
fitWidth();
</script>
</body>
</html>
```

Why the page builds every node with `createElementNS` and `textContent`: a label is set
as text, never parsed as markup, so a label holding `<b>` or `&` shows as written. An
arrow's label sits on a patch of background colour, so the line breaks behind it as it
does in the editor. The script takes the SVG namespace from the empty `<svg>` in the markup,
which the HTML parser creates with the right one.
