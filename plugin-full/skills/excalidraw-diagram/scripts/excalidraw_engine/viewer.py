"""The self-contained HTML viewer: the scene embedded in a page that renders it
with the official Excalidraw component, and the verb that rebuilds that page from an
existing .excalidraw file.

The page carries its renderer by default — the vendored runtime from `assets.py` is
inlined, so it opens with no network at all. `offline=False` links the unpkg CDN
instead, which keeps the page around 100 KB but needs a connection on first open."""

import html
import json
import os
import re
import sys

from . import assets

# The viewer page. It is a template, not logic: keeping it as a module constant
# leaves `html_page` as the one substitution step it performs, and puts the markup
# where a reader looks for markup. `__RUNTIME__` is the whole renderer — inlined
# scripts and fonts, or CDN script tags — so the two modes differ in one block.
_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>__TITLE__ — Excalidraw</title>
<style id="page">
  html,body{margin:0;height:100%}
  body{display:flex;flex-direction:column;font-family:ui-sans-serif,system-ui,sans-serif;background:#fff}
  #bar{display:flex;gap:.5rem;align-items:center;padding:.5rem .75rem;
       border-bottom:1px solid #e9ecef;background:#fafafa}
  #bar b{font-size:.95rem;color:#1e1e1e}
  #bar small{color:#868e96}
  #bar .sp{flex:1}
  #regions{display:flex;gap:.5rem;padding:.4rem .75rem;overflow-x:auto;
       border-bottom:1px solid #e9ecef;background:#fafafa}
  #regions:empty{display:none}
  #regions button{flex:none;max-width:16rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  #bar button,#regions button{font:inherit;font-size:.85rem;padding:.35rem .7rem;border:1px solid #ced4da;
       border-radius:6px;background:#fff;cursor:pointer}
  #bar button:hover,#regions button:hover{background:#f1f3f5}
  #app{flex:1;min-height:0}
  @media (max-width:800px){#bar small{display:none}}
  #fallback{display:none;padding:2rem;color:#495057;max-width:640px;margin:0 auto;line-height:1.6}
  #fallback code{background:#f1f3f5;padding:.1rem .3rem;border-radius:4px}
</style>
</head>
<body>
<div id="bar">
  <b id="name">__TITLE__</b>
  <small>· Excalidraw scene</small>
  <span class="sp"></span>
  <button id="edit">✎ Edit</button>
  <button id="html">⬇ Save HTML</button>
  <button id="dl">⬇ Download .excalidraw</button>
</div>
<div id="regions"></div>
<div id="app"></div>
<div id="fallback">
  <h2>Couldn't load the Excalidraw renderer</h2>
  <p>The diagram is still embedded in this file. Download it below and open it
     at <a href="https://excalidraw.com" target="_blank" rel="noopener">excalidraw.com</a>
     (menu → Open) or drag the file onto the canvas.</p>
  <p><button id="dl2">⬇ Download .excalidraw</button></p>
</div>

__RUNTIME__
<script id="scene" type="application/json">__SCENE__</script>
<script>
// The page as written, copied before the editor mounts: what "Save HTML" writes back with
// the scene as it stands. The runtime has already added its own tags after the page's
// style; they go, or each save would carry another set.
const PAGE = document.documentElement.cloneNode(true);
for (const own = PAGE.querySelector("#page"); own.nextSibling;) own.nextSibling.remove();
const SCENE = JSON.parse(document.getElementById("scene").textContent);
const NAME = document.getElementById("name").textContent;
// The page opens for looking: a drag pans and the wheel zooms, and Edit turns the tools on.
// It is still an editor, so the file it hands back is the scene as it stands now:
// the live elements when the renderer is up, the embedded scene only when it is not.
// `edited` compares the scene version with the one last saved. Until the reader
// first presses Edit the baseline follows the scene, because loading the fonts
// re-measures every label and bumps the version with no edit made.
let api = null, saved = null, edited = false, touched = false;
let editing = false, unlocked = false;

function current(){
  const E = window.ExcalidrawLib;
  if (api && E && E.serializeAsJSON)
    return E.serializeAsJSON(api.getSceneElements(), api.getAppState(),
                             api.getFiles(), "local");
  return JSON.stringify(SCENE, null, 2);
}

function save(text, type, name){
  const blob = new Blob([text], {type: type});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
  if (api) saved = window.ExcalidrawLib.getSceneVersion(api.getSceneElements());
  edited = false;
}
function download(){ save(current(), "application/json", NAME + ".excalidraw"); }
function saveHtml(){
  PAGE.querySelector("#scene").textContent = current().replace(/</g, "\\\\u003c");
  save("<!DOCTYPE html>\\n" + PAGE.outerHTML, "text/html", NAME + ".html");
}
document.getElementById("dl").onclick = download;
document.getElementById("html").onclick = saveHtml;
const dl2 = document.getElementById("dl2"); if (dl2) dl2.onclick = download;
// A refresh or a closed tab would drop the edits without a word.
window.addEventListener("beforeunload", function(ev){
  if (edited) { ev.preventDefault(); ev.returnValue = ""; }
});

// These elements at the window's full width, never above 100%: centred when they are shorter
// than the window, else from their top, under the menu button. `whole` fits the height too;
// `from` puts that scene y at the top instead.
function show(elements, whole, from){
  const st = api.getAppState(), side = 24, top = 72;
  const [x0, y0, x1, y1] = window.ExcalidrawLib.getCommonBounds(elements);
  const z = Math.max(0.1, Math.min(1, (st.width - 2 * side) / Math.max(1, x1 - x0),
                                   whole ? (st.height - top - side) / Math.max(1, y1 - y0) : 1));
  api.updateScene({appState: {zoom: {value: z},
    scrollX: (st.width / z - x1 - x0) / 2,
    scrollY: from === undefined ? Math.max(top / z - y0, (st.height / z - y1 - y0) / 2)
                                : top / z - from}});
}

// One button per section() heading, and one for the whole scene. A region runs from its
// heading to the next one. A click reads the scene as it stands, so a moved heading still works.
function headings(elements){
  return elements.filter(e => !e.isDeleted && e.type === "text" && e.customData && e.customData.section)
                 .sort((a, b) => a.y - b.y);
}
function showRegion(id){
  const all = api.getSceneElements(), heads = headings(all), i = heads.findIndex(h => h.id === id);
  if (i < 0) return;
  const from = heads[i].y, to = i + 1 < heads.length ? heads[i + 1].y : Infinity;
  show(all.filter(function(e){
    const b = window.ExcalidrawLib.getCommonBounds([e]), mid = (b[1] + b[3]) / 2;
    return mid >= from && mid < to;
  }), false, from);
}
function regionButtons(elements){
  const bar = document.getElementById("regions"), heads = headings(elements);
  bar.textContent = "";
  if (!heads.length) return;
  const add = function(text, full, go){
    const b = document.createElement("button");
    b.textContent = text; b.title = full;
    b.onclick = function(){ if (api) { touched = true; go(); } };
    bar.appendChild(b);
  };
  add("Whole scene", "Whole scene", () => show(api.getSceneElements(), true));
  for (const h of heads) {     // the heading up to its aside: "2 - USE   (left -> right)"
    const short = h.text.split(/\\s{2,}|\\n|[(:]/)[0].trim();
    add(/\\p{L}/u.test(short) ? short : h.text, h.text, () => showRegion(h.id));   // "3: USE" stays whole
  }
}

// The wheel zooms about the cursor. Over a menu it scrolls the menu, and with a modifier
// key it keeps what Excalidraw does: Ctrl or a pinch zooms, Shift scrolls sideways.
function wheelZoom(ev){
  if (!api || ev.target.tagName !== "CANVAS" || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
  ev.preventDefault(); ev.stopPropagation();
  const st = api.getAppState(), z = st.zoom.value;
  const n = Math.min(30, Math.max(0.1, z * Math.exp(-ev.deltaY * (ev.deltaMode ? 30 : 1) * 0.0015)));
  const px = ev.clientX - st.offsetLeft, py = ev.clientY - st.offsetTop;
  api.updateScene({appState: {zoom: {value: n},
    scrollX: st.scrollX + px / n - px / z, scrollY: st.scrollY + py / n - py / z}});
}

// A link to a diagram beside this page opens in this tab, so Back returns. An address with a
// scheme, or with a character a browser drops ("java\\nscript:" is a scheme again), stays with
// Excalidraw, which cleans it and opens a new tab. On a narrow screen Excalidraw opens a link only
// from its small arrow, so a tap or a click anywhere in the shape is read here as well.
const beside = link => !!link && !/[\\u0000-\\u001f]|^\\s*([a-z][a-z0-9+.-]*:|[\\\\/]{2})/i.test(link);
let tap = null;
function tapDown(ev){ tap = ev.isPrimary && ev.target.tagName === "CANVAS" ? ev : null; }
function tapUp(ev){
  if (!tap || !api || editing || Math.hypot(ev.clientX - tap.clientX, ev.clientY - tap.clientY) > 6) return;
  const st = api.getAppState(), z = st.zoom.value, near = 6 / z;
  const x = (ev.clientX - st.offsetLeft) / z - st.scrollX, y = (ev.clientY - st.offsetTop) / z - st.scrollY;
  const hit = api.getSceneElements().filter(e => beside(e.link) && x > e.x - near && x < e.x + e.width + near
                                                 && y > e.y - near && y < e.y + e.height + near).pop();
  if (hit) window.location.href = hit.link;
}

window.addEventListener("load", function(){
  const editButton = document.getElementById("edit");
  try {
    const E = window.ExcalidrawLib;
    if (!E || !window.React || !window.ReactDOM) throw new Error("runtime not loaded");
    const root = window.ReactDOM.createRoot(document.getElementById("app"));
    const initialData = {
      elements: SCENE.elements,
      files: SCENE.files,
      appState: { viewBackgroundColor: (SCENE.appState || {}).viewBackgroundColor },
      scrollToContent: true
    };
    const render = () => root.render(window.React.createElement(E.Excalidraw, {
      initialData: initialData,
      excalidrawAPI: function(a){ api = a; },
      onChange: function(elements){
        const v = E.getSceneVersion(elements);
        if (!unlocked) saved = v;
        edited = v !== saved;
      },
      onLinkOpen: function(element, ev){
        if (beside(element.link)) { ev.preventDefault(); window.location.href = element.link; }
      },
      viewModeEnabled: !editing,
      zenModeEnabled: false,
      gridModeEnabled: false,
      UIOptions: { canvasActions: { loadScene: false } }
    }));
    regionButtons(SCENE.elements);
    render();
    editButton.onclick = function(){
      editing = !editing; unlocked = true;
      editButton.textContent = editing ? "✓ Done editing" : "✎ Edit";
      if (!editing && api) {
        api.updateScene({appState: {selectedElementIds: {}}});
        regionButtons(api.getSceneElements());      // a heading may have been edited
      }
      render();
    };
    // initialData.scrollToContent centres the scene at 100%, which cuts a wide one off. A fit
    // asked for before the renderer has loaded the scene is lost, so it waits for that, up
    // to a minute, and gives way to a reader who has already moved the view.
    let waits = 600;
    (function fit(){
      if (touched) return;
      if (api && !api.getAppState().isLoading && api.getSceneElements().length) show(api.getSceneElements());
      else if (waits--) setTimeout(fit, 100);
    })();
    document.getElementById("app").addEventListener("wheel", wheelZoom,
                                                    {capture: true, passive: false});
    document.getElementById("app").addEventListener("pointerdown", tapDown, true);
    document.getElementById("app").addEventListener("pointerup", tapUp, true);
    for (const ev of ["pointerdown", "keydown", "wheel"])
      document.getElementById("app").addEventListener(ev, function(){ touched = true; },
                                                      true);
  } catch (err) {
    console.error(err);
    editButton.style.display = document.getElementById("html").style.display = "none";
    document.getElementById("app").style.display = "none";
    document.getElementById("fallback").style.display = "block";
  }
});
</script>
</body>
</html>
"""


_CDN_RUNTIME = """<script>window.EXCALIDRAW_ASSET_PATH = "__CDN__";</script>
<script crossorigin
  src="https://unpkg.com/react@18.2.0/umd/react.production.min.js"></script>
<script crossorigin
  src="https://unpkg.com/react-dom@18.2.0/umd/react-dom.production.min.js"></script>
<script crossorigin src="__CDN__excalidraw.production.min.js"></script>"""


def _offline_default():
    """Offline unless the environment opts out with EXCALIDRAW_DIAGRAM_OFFLINE=0 —
    the escape hatch for a job that wants 100 KB pages and has a network anyway."""
    return os.environ.get("EXCALIDRAW_DIAGRAM_OFFLINE", "1").lower() \
        not in ("0", "false", "no")


def _runtime(offline):
    """The renderer block: the vendored scripts and fonts inlined, or CDN tags."""
    if not offline:
        return _CDN_RUNTIME.replace("__CDN__", assets.CDN)
    # "./" and not "": the bundle reads `window.EXCALIDRAW_ASSET_PATH || <unpkg>`, so
    # an empty string is falsy and would send the page to unpkg for the fonts and the
    # lazy chunk — the one thing an offline page must not do. A relative path resolves
    # beside the file, finds nothing, and asks no one. The font rules that follow the
    # bundle's own supply the faces it would have fetched.
    block = ['<script>window.EXCALIDRAW_ASSET_PATH = "./";</script>']
    block += ["<script>%s</script>" % s for s in assets.scripts()]
    block.append("<style>%s</style>" % assets.font_faces())
    return "\n".join(block)


def html_page(title, scene, offline=None):
    # implements: REQ-EXCALIDRAW-854
    # implements: REQ-EXCALIDRAW-864
    """The scene rendered into the standalone viewer page. `offline` defaults to the
    environment's answer (on), inlining the vendored runtime so the page opens with no
    network; `offline=False` links the CDN instead. A missing vendored runtime warns
    and falls back to the CDN rather than writing a page that renders nothing."""
    if offline is None:
        offline = _offline_default()
    if offline and not assets.available():
        print("WARNING [viewer]: the vendored Excalidraw runtime is incomplete — "
              "writing a CDN viewer, which needs a network connection on first open.",
              file=sys.stderr)
        offline = False
    # `<` as an escape, or a label that spells </script> would end the script early.
    parts = {"TITLE": html.escape(title), "RUNTIME": _runtime(offline),
             "SCENE": json.dumps(scene).replace("<", "\\u003c")}
    # One pass, so a placeholder occurring inside a substituted value (a scene that
    # spells __RUNTIME__ in a label, say) is left alone instead of being expanded.
    return re.sub(r"__(TITLE|SCENE|RUNTIME)__", lambda m: parts[m.group(1)],
                  _HTML_TEMPLATE)


def load_scene(scene_path):
    """The scene dict an .excalidraw file holds. Raises ValueError if the file is not
    a valid Excalidraw scene (a JSON object carrying an 'elements' list of element
    objects), and JSONDecodeError, a ValueError too, on bad JSON."""
    with open(scene_path, encoding="utf-8") as f:
        scene = json.load(f)
    elements = scene.get("elements") if isinstance(scene, dict) else None
    if (not isinstance(scene, dict) or not isinstance(elements, list)
            or not all(isinstance(e, dict) for e in elements)):
        raise ValueError(
            f"{scene_path}: not a valid Excalidraw scene "
            "(expected a JSON object with an 'elements' list of element objects)")
    return scene


def render_html(scene_path, out_dir=None, offline=None):
    # implements: REQ-EXCALIDRAW-848
    """Regenerate the self-contained .html viewer from an existing .excalidraw
    scene file — e.g. one edited on excalidraw.com, for which there is no
    generator script to re-run. Writes <basename>.html beside the scene unless
    out_dir is given; `offline` is `html_page`'s, so the page carries its renderer
    unless told otherwise. Returns the .html path. Raises ValueError if the file is
    not a valid Excalidraw scene (a JSON object carrying an 'elements' list of
    element objects)."""
    scene = load_scene(scene_path)
    base = os.path.splitext(os.path.basename(scene_path))[0]
    out_dir = out_dir or (os.path.dirname(os.path.abspath(scene_path)))
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, base + ".html")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(html_page(base, scene, offline))
    return out_path
