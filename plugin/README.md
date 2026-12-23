# Excalidraw Diagram

Describe a system, a flow or an architecture, and Claude draws it for you as an Excalidraw
diagram that someone new to the subject can read.

This is an unofficial plugin, not affiliated with Excalidraw.

## What you get

Each request produces two files:

| File | What it is for |
|---|---|
| `<name>.excalidraw` | **Changing the diagram.** Open it in the Excalidraw editor; every box, arrow and label can be moved or rewritten. |
| `<name>.html` | **Looking at the diagram.** Double-click it to open it in a browser. Drag to move, use the wheel to zoom. It cannot be edited. |

Every diagram has a title and a stated reading direction. When it uses colours or special
terms, it also has a legend and a glossary.

## How to use it

Ask in your own words, in any language. For example:

1. "Draw the architecture of this repo."
2. "Make a flowchart of our order process: the customer pays, we check the stock, then we
   ship or refund."
3. "I don't understand how our login works. Explain it with a diagram."

The plugin is for requests that ask for a picture. If you only ask how something works, Claude
answers as usual. It writes files only when you asked for a diagram or said yes to one.

## What it does on your computer

- **Reads** the files needed to understand what you asked about, such as a project's README.
- **Writes** the two files above, in the folder you name or the current one, and nothing else.
- **Runs nothing.** The plugin contains only written instructions, an example diagram and an
  icon. It changes no settings.
- **Sends nothing.** It connects to no outside service and asks for no account or key.

The HTML page contains a short, readable script that draws the diagram and handles moving and
zooming. The page works offline.

## Limits and fixes

- **Claude places every shape itself**, following written layout rules and checking the result.
  A large diagram can still come out with a crowded spot. Say which part is hard to read and
  ask Claude to fix it.
- **A diagram with too much in it** is easier to read when split. Ask for an overview first,
  then for a detail of one part.
- **The HTML page does not follow later edits.** After changing the `.excalidraw` file, ask
  Claude to write the page again.

## Help

For a question or a bug, open an issue in the plugin's public repository,
`alxmax/excalidraw-diagram`. Report a security problem privately, with "Report a vulnerability"
in that repository's Security tab.

## License

Apache-2.0
