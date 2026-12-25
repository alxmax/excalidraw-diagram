# implements: ARCH-EXCALIDRAW-030
"""The excalidraw-diagram builder, one module per responsibility.

Import it through `excalidraw_builder` — that facade is the stable name the skill,
the examples and every generated stub use; this package is how it is organised.

    style       Paint, Font — what a caller says about colour and type
    geometry    Rect and the pure layout maths
    canvas      the shared element and geometry state
    shapes      box(), the ISO 5807 set, frame()
    connectors  arrow(), path(), route_under()
    arrange     arrange()/row()/column()/grid(), pipeline(), enclose(), lane()
    annotate    title(), label(), section(), legend(), glossary(), takeaway(), note(), purpose()
    pack        pack() — coordinate-free graph layout
    complete    left_out(): is everything pack() was given in the drawing
    checks      the seven inspection checks and the four design checks
    gates       Gates and save()
    values      a text that takes its value from a file: read_value()
    recipe      what a diagram was made from, kept in its file
    levels      a large system as an overview and the diagrams it opens
    scene       Scene, assembled from the above
    assets      the vendored Excalidraw runtime the offline viewer inlines
    viewer      the HTML viewer and render_html()
    svg         the scene as a standalone SVG: scene_svg(), render_svg()
    discover    discover_stub()
    spec        scene_from_spec() / scene_from_json()
    split       where to cut a graph past the node budget
    rebuild     rebuild(): make a diagram again from its recipe
    cli         the command line
    selftest    the no-argument smoke run

The data-model command, SQL or dbt -> tables -> the graph `spec` draws:

    ddl         CREATE/ALTER TABLE -> Table records
    names       a CamelCase or snake_case name as words
    dbt         a dbt project -> the same records, and its ref() lineage
    miniyaml    the YAML subset dbt's schema files and a roles file need
    classify    each table's role: fact, dimension, bridge or unknown
    roles       a roles file that overrides the classifier
    review      the modelling rules behind the "review:" lines
    explain     the words: legend, glossary, subtitle
    sides       which facts go on the far side of the dimensions
    stars       one more scene per fact when the schema is large
    mapping     a dbt project's source-to-target mapping
    data_model  graph_from_tables(), scene_from_ddl(), scene_from_dbt()
"""

from .data_model import scene_from_dbt, scene_from_ddl
from .discover import discover_components, discover_stub, render_stub
from .gates import Gates
from .geometry import Rect, fit_text
from .pack import PackOptions
from .rebuild import rebuild
from .scene import Scene
from .spec import scene_from_json, scene_from_spec
from .style import DASHED, FILL, STROKE, Font, Paint
from .svg import render_svg, scene_svg
from .values import read_value
from .viewer import html_page, render_html

__all__ = [
    "DASHED", "FILL", "Font", "Gates", "PackOptions", "Paint", "Rect", "STROKE", "Scene",
    "discover_components", "discover_stub", "fit_text", "html_page", "read_value", "rebuild", "render_html",
    "render_stub", "render_svg", "scene_from_dbt", "scene_from_ddl", "scene_from_json", "scene_from_spec", "scene_svg",
]
