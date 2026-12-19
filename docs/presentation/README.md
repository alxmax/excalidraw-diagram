# Presentation site

Serve the repository's `docs/` directory, for example with `python -m http.server 8080 --directory docs` from the root. Open http://localhost:8080/ in a browser. The page has no build step or runtime network dependencies.

GitHub Pages should serve the `/docs` folder of `main` (Settings → Pages → Deploy from a branch). The public address after enabling Pages and merging is https://alxmax.github.io/excalidraw-diagram/.

## Smoke check

- Open the homepage. Drag, pause, reset, and try the arrow keys with the scene focused. Home resets the angle.
- In `#gallery`, move between the six diagrams with the keyboard or paging controls. Select the centre diagram, toggle zoom and close with Escape.
- Play each walkthrough, pause, select a step, replay and open the result. “This repo” opens the repository map. “Sign-in flow” opens the sign-in sequence. Switching examples resets the walkthrough to the prompt. The demo uses checked-in PNGs and runs without Claude Code.
- Check the installation text against the repository README and test the copy button over HTTPS or localhost.
- On a phone, drag the center of the paper along each axis and scroll from the edges. Check a narrow viewport and reduced motion. The initial scene should stay still with reduced motion.

The seven PNGs live in `docs/` and are shared with the repository documentation. The sketch is drawn in `scene.js`. The page uses system fonts and inline SVG lettering for “diagrams.” Check the browser network panel on reload to confirm there are no font downloads or requests to third-party hosts.
