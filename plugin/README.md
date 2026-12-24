# Excalidraw Diagram

Describe a system, a flow or an architecture, and Claude draws it for you as an Excalidraw
diagram that someone new to the subject can read.

This is an unofficial plugin, not affiliated with Excalidraw.

## What you get

Each diagram is two files:

| File | What it is for |
|---|---|
| `<name>.excalidraw` | **Changing the diagram.** Open it in the Excalidraw editor; every box, arrow and label can be moved or rewritten. |
| `<name>.html` | **Looking at the diagram.** Double-click it to open it in a browser. Drag to move, use the wheel to zoom. It cannot be edited. |

Every diagram has a title and a stated reading direction. When it uses colours or special
terms, it also has a legend and a glossary.

A system too large for one picture becomes several: an overview with one box per part, and a
diagram per part. The box names the file that holds its part.

## How to use it

Ask in your own words, in any language. For example:

1. "Draw the architecture of this repo."
2. "Make a flowchart of our order process: the customer pays, we check the stock, then we
   ship or refund."
3. "I don't understand how our login works. Explain it with a diagram."

The plugin is for requests that ask for a picture. If you only ask how something works, Claude
answers as usual. It writes files only when you asked for a diagram or said yes to one.

## What it does on your computer

- **Reads** only the files in your project that the diagram you asked for is about, such as its
  README.
- **Writes** the two files above for each diagram, in the folder you name or the current one, and nothing else.
- **Runs no program.** The plugin contains only written instructions, an example diagram and an
  icon. It changes no settings and keeps nothing between conversations.
- **Opens no network connection** and asks for no account or key.

The HTML page contains one short, readable script. It runs only in your browser, when you open
the page. It draws the diagram and lets you move and zoom it. It loads, sends and stores nothing.

## Your data

- The plugin collects no data, sends no data and has no service of its own. Its author receives
  nothing from you.
- What you describe and the files Claude reads stay in your Claude conversation, as with any other
  request to Claude.
- The two files are saved on your computer. They hold only what is in the diagram. Nobody else
  sees them unless you share them.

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
