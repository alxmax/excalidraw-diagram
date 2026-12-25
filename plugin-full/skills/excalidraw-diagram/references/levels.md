# A system too large for one picture

A region past 12 nodes, or a file past 40, is not read, and `save()` refuses it. Split it
into levels instead of drawing it smaller. For a graph description the refusal ends with one
way to cut it, by which nodes talk to each other. Take it as a start: a part needs a name, and
its boundary should follow what the reader knows.

| Diagram | Shows | Leaves out |
|---|---|---|
| **The overview** | one box per part, and what passes between them | everything inside a part |
| **One per part** | what it is given, its own steps, what it hands on | the inside of its neighbours, drawn as one linked box each |
| **One journey** | a single case from end to end, through every part it touches | the cases that differ |

A part that outgrows the budget is split the same way. Long prose belongs in a document
beside the diagrams, not in more boxes. Five to seven parts make a good overview; more
usually means two of them are one.

## From a graph description

Give a node a graph of its own under `details`, by node id:

```jsonc
{
  "name": "library",
  "title": "City library",
  "subtitle": "Left to right. Click a box to open it.",
  "roles": {"module": "blue"},
  "nodes": [{"id": "loans", "label": "Loans", "fill": "module"}, {"id": "holds", "fill": "module"}],
  "edges": [{"src": "loans", "dst": "holds", "label": "returned"}],
  "details": {
    "loans": {
      "subtitle": "Left to right: a copy leaves and comes back.",
      "nodes": [{"id": "ask", "label": "loan request"}, {"id": "loan", "sublabel": "due date"},
                {"id": "holds", "label": "Holds", "fill": "module", "link": "library-holds.html"}],
      "edges": [{"src": "ask", "dst": "loan"}, {"src": "loan", "dst": "holds"}]
    }
  }
}
```

One `scene --from-json` run writes the whole set into one folder: `library`, `library-loans`.

- **The box opens its diagram**, and each diagram has a line over its title that opens the one
  above it. In the `.html` a click goes to it in the same tab, so Back returns.
- **A detail takes the look above it**: `seed`, `accent`, `edge_style`, and the roles its own nodes
  use, so a colour means one thing in the whole set. Its title is "<overview>: <node>". Any key it
  sets itself wins; `name` replaces the node id in its file name.
- **A neighbour is one box** with `"link": "<name>-<node>.html"`. A link to a file that is not
  there is a warning. `link` also takes a web address.
- **The set is judged whole.** If one diagram fails a gate, the error names it and no file is written.
- **`rebuild` on any of them rebuilds the set** from the `graph.json` as it is now.
- **Keep the files together.** The links are relative: they work in the `.html` and `.svg` files of
  one folder, not in an `.excalidraw` opened on excalidraw.com.

[`levels_example.json`](levels_example.json) is a complete invented system: an overview, five
modules and one journey. Build it with `scene --from-json references/levels_example.json -o out/`.

## From a generator

One `Scene` per diagram, one `save()` each, joined with `link()`:

```python
overview = Scene(seed=7)
loans = overview.box("Loans", (40, 60), paint="blue")
overview.link(loans, "library-loans.html")          # the file the next scene writes
overview.save("library", out_dir, gates=Gates.strict())

part = Scene(seed=7)
part.link(part.label("← City library", (40, -110), font=Font(16, "blue", "left")), "library.html")
# ... its own nodes ...
part.save("library-loans", out_dir, gates=Gates.strict())
```

## When it must stay whole

A wall poster, a printed register: say why, in the diagram itself. `Gates.strict(oversize="printed
on one sheet for the wall")`, or `"oversize": "..."` in the graph, turns the refusal into a warning
and keeps the sentence in the file (`customData.oversize`). There is no way past it without one.
