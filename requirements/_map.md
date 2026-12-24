---
generated: 2026-12-24
engine: 2026-12-22.6
nodes: 59
edges: 6
design pass-rate: 82% (32/39 source files without a design candidate)
---

# Requirement Map

## System Map

_Capabilities grouped by area; thick border = bus; arrows = `depends_on`. Edges into the bus/hubs are hidden (the Dependency Map shows area-level coupling)._

```mermaid
graph LR
  subgraph sg_ARCH["ARCH"]
    ARCH_DATAMODEL_036["A data model drawn and reviewed from its SQL<br><small>ARCH-DATAMODEL-036</small>"]
    ARCH_EXCALIDRAW_030["Excalidraw scene builder — core API<br><small>ARCH-EXCALIDRAW-030</small>"]
    ARCH_EXCALIDRAW_031["Excalidraw quality gates<br><small>ARCH-EXCALIDRAW-031</small>"]
    ARCH_EXCALIDRAW_032["Excalidraw builder entry points: CLI verbs and MCP tools<br><small>ARCH-EXCALIDRAW-032</small>"]
    ARCH_EXCALIDRAW_033["Explanatory output — a diagram a reader with no context can decode<br><small>ARCH-EXCALIDRAW-033</small>"]
    ARCH_EXCALIDRAW_034["Graph auto-layout — a diagram from ids and edges alone<br><small>ARCH-EXCALIDRAW-034</small>"]
    ARCH_RELEASE_035["A released version reaches the people who installed it<br><small>ARCH-RELEASE-035</small>"]
  end
  subgraph sg_REQ["REQ"]
    REQ_EXCALIDRAW_844["Shape, layout, and annotation vocabulary<br><small>REQ-EXCALIDRAW-844</small>"]
    REQ_EXCALIDRAW_845["Connectors and the save() contract<br><small>REQ-EXCALIDRAW-845</small>"]
    REQ_EXCALIDRAW_853["The three call values: at, paint and font<br><small>REQ-EXCALIDRAW-853</small>"]
    REQ_EXCALIDRAW_854["The viewer carries its renderer<br><small>REQ-EXCALIDRAW-854</small>"]
    REQ_EXCALIDRAW_864["Reading and editing in the viewer page<br><small>REQ-EXCALIDRAW-864</small>"]
    REQ_EXCALIDRAW_846["Named gates: crossing, legend, and overflow checks<br><small>REQ-EXCALIDRAW-846</small>"]
    REQ_EXCALIDRAW_847["Text-overlap, label-fit gates, and the two hard gates<br><small>REQ-EXCALIDRAW-847</small>"]
    REQ_EXCALIDRAW_860["Design gates: one focus and text that reads<br><small>REQ-EXCALIDRAW-860</small>"]
    REQ_EXCALIDRAW_866["The node budget: a picture too large to read is refused<br><small>REQ-EXCALIDRAW-866</small>"]
    REQ_EXCALIDRAW_861["Right-angle connectors and the orthogonal gate<br><small>REQ-EXCALIDRAW-861</small>"]
    REQ_EXCALIDRAW_848["Smoke test, render and discover verbs<br><small>REQ-EXCALIDRAW-848</small>"]
    REQ_EXCALIDRAW_850["The scene verb: a described graph becomes both files<br><small>REQ-EXCALIDRAW-850</small>"]
    REQ_EXCALIDRAW_852["The MCP server: the same entry points as tools<br><small>REQ-EXCALIDRAW-852</small>"]
    REQ_EXCALIDRAW_856["SVG export, on request<br><small>REQ-EXCALIDRAW-856</small>"]
    REQ_EXCALIDRAW_865["A large system is a set of linked diagrams<br><small>REQ-EXCALIDRAW-865</small>"]
    REQ_EXCALIDRAW_867["A diagram keeps the recipe it was made from<br><small>REQ-EXCALIDRAW-867</small>"]
    REQ_EXCALIDRAW_868["rebuild: a diagram made again from its recipe<br><small>REQ-EXCALIDRAW-868</small>"]
    REQ_EXCALIDRAW_869["A text takes its value from a file<br><small>REQ-EXCALIDRAW-869</small>"]
    REQ_EXCALIDRAW_870["A diagram says how far to trust it<br><small>REQ-EXCALIDRAW-870</small>"]
    REQ_EXCALIDRAW_862["Teaching additions: steps, takeaway, margin notes, two-tier text<br><small>REQ-EXCALIDRAW-862</small>"]
    REQ_EXCALIDRAW_851["pack(): layering, ordering, and routing what will not go straight<br><small>REQ-EXCALIDRAW-851</small>"]
    REQ_EXCALIDRAW_858["pack(): what a node says about itself<br><small>REQ-EXCALIDRAW-858</small>"]
    REQ_RELEASE_855["check_versions.py: every copy of the version agrees<br><small>REQ-RELEASE-855</small>"]
    REQ_RELEASE_857["check_versions.py --bump: start a release with no copy left behind<br><small>REQ-RELEASE-857</small>"]
    REQ_DATAMODEL_900["Reading tables, keys and foreign keys from DDL<br><small>REQ-DATAMODEL-900</small>"]
    REQ_DATAMODEL_901["Tables as the graph the builder already draws<br><small>REQ-DATAMODEL-901</small>"]
    REQ_DATAMODEL_902["A role, a confidence and a reason for every table<br><small>REQ-DATAMODEL-902</small>"]
    REQ_DATAMODEL_903["Five review rules over the classified tables<br><small>REQ-DATAMODEL-903</small>"]
    REQ_DATAMODEL_904["Review findings named in the table's box and explained<br><small>REQ-DATAMODEL-904</small>"]
    REQ_DATAMODEL_905["Columns inside the table nodes, on request<br><small>REQ-DATAMODEL-905</small>"]
    REQ_DATAMODEL_906["A roles file that corrects the classifier<br><small>REQ-DATAMODEL-906</small>"]
    REQ_DATAMODEL_907["A dbt project read as tables, foreign keys and lineage<br><small>REQ-DATAMODEL-907</small>"]
    REQ_DATAMODEL_908["A YAML subset reader for dbt schema files<br><small>REQ-DATAMODEL-908</small>"]
    REQ_DATAMODEL_909["A source-to-target mapping that says when it cannot tell<br><small>REQ-DATAMODEL-909</small>"]
    REQ_DATAMODEL_910["dbt lineage drawn only on request, and labelled<br><small>REQ-DATAMODEL-910</small>"]
    REQ_DATAMODEL_911["A data-model diagram a stranger can read<br><small>REQ-DATAMODEL-911</small>"]
    REQ_DATAMODEL_912["The mapping file is written only for a diagram that was drawn<br><small>REQ-DATAMODEL-912</small>"]
    REQ_DATAMODEL_913["Facts sharing dimensions on opposite sides of them<br><small>REQ-DATAMODEL-913</small>"]
    REQ_DATAMODEL_914["Three kinds of line and one frame for what is outside the star<br><small>REQ-DATAMODEL-914</small>"]
    REQ_DATAMODEL_915["Five more review rules: key types, dimensions, shared dimensions, lists of keys<br><small>REQ-DATAMODEL-915</small>"]
    REQ_DATAMODEL_916["A keys-only table joining two: bridge or factless fact<br><small>REQ-DATAMODEL-916</small>"]
    REQ_DATAMODEL_917["Altered tables, SQL Server scripts, and no foreign key left unread<br><small>REQ-DATAMODEL-917</small>"]
    REQ_DATAMODEL_918["A large schema: one picture of all of it, and one per fact<br><small>REQ-DATAMODEL-918</small>"]
    REQ_DATAMODEL_919["One fact with many dimensions, drawn with straight arrows<br><small>REQ-DATAMODEL-919</small>"]
    REQ_DATAMODEL_920["CamelCase names mean the same as snake_case ones<br><small>REQ-DATAMODEL-920</small>"]
    REQ_DATAMODEL_921["Partitions are drawn as the one table they belong to<br><small>REQ-DATAMODEL-921</small>"]
    REQ_DATAMODEL_922["Warehouse advice is given to a warehouse only<br><small>REQ-DATAMODEL-922</small>"]
    REQ_DATAMODEL_923["The review leaves the layout of the tables alone<br><small>REQ-DATAMODEL-923</small>"]
    REQ_EXCALIDRAW_849["Colour and term keys: legend() and glossary()<br><small>REQ-EXCALIDRAW-849</small>"]
    REQ_EXCALIDRAW_859["Flipped edges: a source laid out beyond its target<br><small>REQ-EXCALIDRAW-859</small>"]
    REQ_EXCALIDRAW_863["pack(): nothing asked for is missing from the drawing<br><small>REQ-EXCALIDRAW-863</small>"]
  end
  subgraph sg_misc["misc"]
    SYS_DIAGRAM_001["Stakeholder need — a picture of the system, without a drawing session<br><small>SYS-DIAGRAM-001</small>"]
  end
  ARCH_DATAMODEL_036 --> ARCH_EXCALIDRAW_030
  ARCH_EXCALIDRAW_031 --> ARCH_EXCALIDRAW_030
  ARCH_EXCALIDRAW_032 --> ARCH_EXCALIDRAW_030
  ARCH_EXCALIDRAW_033 --> ARCH_EXCALIDRAW_030
  ARCH_EXCALIDRAW_034 --> ARCH_EXCALIDRAW_030
  ARCH_EXCALIDRAW_034 --> ARCH_EXCALIDRAW_031
```

## Requirement-to-Code

_Each system/architecture requirement → its code; arrow label = role (`implements` / `tested-by`). Red = confirmed but no code linked (a gap); grey = baseline/draft, not linked yet (expected). Code-level requirements are omitted here (see the viewer)._

```mermaid
graph LR
  ARCH_DATAMODEL_036["A data model drawn and reviewed from its SQL<br><small>ARCH-DATAMODEL-036</small>"]
  f_plugin_full_skills_excalidraw_diagram_scripts_test_data_model_py_2["plugin-full/skills/excalidraw-diagram/scripts/test_data_model.py:2"]
  ARCH_DATAMODEL_036 -->|tested-by| f_plugin_full_skills_excalidraw_diagram_scripts_test_data_model_py_2
  f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_engine_data_model_py_1["plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/data_model.py:1"]
  ARCH_DATAMODEL_036 -->|implements| f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_engine_data_model_py_1
  ARCH_EXCALIDRAW_030["Excalidraw scene builder — core API<br><small>ARCH-EXCALIDRAW-030</small>"]
  f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_2["plugin-full/skills/excalidraw-diagram/scripts/excalidraw_builder.py:2"]
  ARCH_EXCALIDRAW_030 -->|implements| f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_2
  f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_2["plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py:2"]
  ARCH_EXCALIDRAW_030 -->|tested-by| f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_2
  f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_engine___init___py_1["plugin-full/skills/excalidraw-diagram/scripts/excalidraw_engine/__init__.py:1"]
  ARCH_EXCALIDRAW_030 -->|implements| f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_engine___init___py_1
  ARCH_EXCALIDRAW_031["Excalidraw quality gates<br><small>ARCH-EXCALIDRAW-031</small>"]
  f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_3["plugin-full/skills/excalidraw-diagram/scripts/excalidraw_builder.py:3"]
  ARCH_EXCALIDRAW_031 -->|implements| f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_3
  f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_3["plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py:3"]
  ARCH_EXCALIDRAW_031 -->|tested-by| f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_3
  ARCH_EXCALIDRAW_032["Excalidraw builder entry points: CLI verbs and MCP tools<br><small>ARCH-EXCALIDRAW-032</small>"]
  f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_4["plugin-full/skills/excalidraw-diagram/scripts/excalidraw_builder.py:4"]
  ARCH_EXCALIDRAW_032 -->|implements| f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_4
  f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_4["plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py:4"]
  ARCH_EXCALIDRAW_032 -->|tested-by| f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_4
  f_plugin_full_skills_excalidraw_diagram_scripts_test_mcp_server_py_1["plugin-full/skills/excalidraw-diagram/scripts/test_mcp_server.py:1"]
  ARCH_EXCALIDRAW_032 -->|tested-by| f_plugin_full_skills_excalidraw_diagram_scripts_test_mcp_server_py_1
  ARCH_EXCALIDRAW_033["Explanatory output — a diagram a reader with no context can decode<br><small>ARCH-EXCALIDRAW-033</small>"]
  f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_5["plugin-full/skills/excalidraw-diagram/scripts/excalidraw_builder.py:5"]
  ARCH_EXCALIDRAW_033 -->|implements| f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_5
  f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_6_1050["plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py:6-1050"]
  ARCH_EXCALIDRAW_033 -->|tested-by| f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_6_1050
  ARCH_EXCALIDRAW_034["Graph auto-layout — a diagram from ids and edges alone<br><small>ARCH-EXCALIDRAW-034</small>"]
  f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_6["plugin-full/skills/excalidraw-diagram/scripts/excalidraw_builder.py:6"]
  ARCH_EXCALIDRAW_034 -->|implements| f_plugin_full_skills_excalidraw_diagram_scripts_excalidraw_builder_py_6
  f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_5["plugin-full/skills/excalidraw-diagram/scripts/test_excalidraw.py:5"]
  ARCH_EXCALIDRAW_034 -->|tested-by| f_plugin_full_skills_excalidraw_diagram_scripts_test_excalidraw_py_5
  ARCH_RELEASE_035["A released version reaches the people who installed it<br><small>ARCH-RELEASE-035</small>"]
  f_scripts_check_versions_py_2["scripts/check_versions.py:2"]
  ARCH_RELEASE_035 -->|implements| f_scripts_check_versions_py_2
  f_scripts_test_check_versions_py_2_33["scripts/test_check_versions.py:2-33"]
  ARCH_RELEASE_035 -->|tested-by| f_scripts_test_check_versions_py_2_33
  SYS_DIAGRAM_001["Stakeholder need — a picture of the system, without a drawing session<br><small>SYS-DIAGRAM-001</small>"]
  style SYS_DIAGRAM_001 fill:#eee,stroke:#bbb,color:#888
```

## Dependency Map

_Area-level coupling: one box per area (N caps), arrow A->B = some capability in A depends on one in B. The System Map has the per-capability detail._

```mermaid
graph LR
  a_ARCH["ARCH<br><small>7 caps</small>"]
  a_REQ["REQ<br><small>51 caps</small>"]
  a_misc["misc<br><small>1 caps</small>"]
```

## Risk & Unknowns

_Requirements needing attention: red = unimplemented (confirmed, no code); orange = unreviewed (promote after review); yellow = untested (implemented but no tested-by — set `test_exempt` to silence), or unverified-intent (open verify-intent question)._

```mermaid
graph LR
  subgraph sg_REQ["REQ"]
    REQ_EXCALIDRAW_866["The node budget: a picture too large to read is refused<br><small>REQ-EXCALIDRAW-866</small><br>unreviewed"]
    REQ_EXCALIDRAW_865["A large system is a set of linked diagrams<br><small>REQ-EXCALIDRAW-865</small><br>unreviewed"]
    REQ_EXCALIDRAW_867["A diagram keeps the recipe it was made from<br><small>REQ-EXCALIDRAW-867</small><br>unreviewed"]
    REQ_EXCALIDRAW_868["rebuild: a diagram made again from its recipe<br><small>REQ-EXCALIDRAW-868</small><br>unreviewed"]
    REQ_EXCALIDRAW_869["A text takes its value from a file<br><small>REQ-EXCALIDRAW-869</small><br>unreviewed"]
    REQ_EXCALIDRAW_870["A diagram says how far to trust it<br><small>REQ-EXCALIDRAW-870</small><br>unreviewed"]
    REQ_DATAMODEL_914["Three kinds of line and one frame for what is outside the star<br><small>REQ-DATAMODEL-914</small><br>untested"]
    REQ_DATAMODEL_915["Five more review rules: key types, dimensions, shared dimensions, lists of keys<br><small>REQ-DATAMODEL-915</small><br>untested"]
    REQ_DATAMODEL_916["A keys-only table joining two: bridge or factless fact<br><small>REQ-DATAMODEL-916</small><br>untested"]
    REQ_DATAMODEL_920["CamelCase names mean the same as snake_case ones<br><small>REQ-DATAMODEL-920</small><br>untested"]
    REQ_DATAMODEL_921["Partitions are drawn as the one table they belong to<br><small>REQ-DATAMODEL-921</small><br>untested"]
    REQ_DATAMODEL_922["Warehouse advice is given to a warehouse only<br><small>REQ-DATAMODEL-922</small><br>untested"]
    REQ_DATAMODEL_923["The review leaves the layout of the tables alone<br><small>REQ-DATAMODEL-923</small><br>untested"]
  end
  style REQ_EXCALIDRAW_866 fill:#fff3cd,stroke:#a66,color:#630
  style REQ_EXCALIDRAW_865 fill:#fff3cd,stroke:#a66,color:#630
  style REQ_EXCALIDRAW_867 fill:#fff3cd,stroke:#a66,color:#630
  style REQ_EXCALIDRAW_868 fill:#fff3cd,stroke:#a66,color:#630
  style REQ_EXCALIDRAW_869 fill:#fff3cd,stroke:#a66,color:#630
  style REQ_EXCALIDRAW_870 fill:#fff3cd,stroke:#a66,color:#630
  style REQ_DATAMODEL_914 fill:#fff9c4,stroke:#aa0,color:#550
  style REQ_DATAMODEL_915 fill:#fff9c4,stroke:#aa0,color:#550
  style REQ_DATAMODEL_916 fill:#fff9c4,stroke:#aa0,color:#550
  style REQ_DATAMODEL_920 fill:#fff9c4,stroke:#aa0,color:#550
  style REQ_DATAMODEL_921 fill:#fff9c4,stroke:#aa0,color:#550
  style REQ_DATAMODEL_922 fill:#fff9c4,stroke:#aa0,color:#550
  style REQ_DATAMODEL_923 fill:#fff9c4,stroke:#aa0,color:#550
```

### Risk Table

| ID | status | members | dependents | risks | recommendation |
| --- | --- | --- | --- | --- | --- |
| REQ-EXCALIDRAW-866 | draft | 4 | 0 | unreviewed | Draft/baseline, not yet validated: review the contract, wire its `tested-by` tests, then promote to `confirmed`. Until then it is tracked, not enforced. |
| REQ-EXCALIDRAW-865 | draft | 5 | 0 | unreviewed | Draft/baseline, not yet validated: review the contract, wire its `tested-by` tests, then promote to `confirmed`. Until then it is tracked, not enforced. |
| REQ-EXCALIDRAW-867 | draft | 5 | 0 | unreviewed | Draft/baseline, not yet validated: review the contract, wire its `tested-by` tests, then promote to `confirmed`. Until then it is tracked, not enforced. |
| REQ-EXCALIDRAW-868 | draft | 3 | 0 | unreviewed | Draft/baseline, not yet validated: review the contract, wire its `tested-by` tests, then promote to `confirmed`. Until then it is tracked, not enforced. |
| REQ-EXCALIDRAW-869 | draft | 3 | 0 | unreviewed | Draft/baseline, not yet validated: review the contract, wire its `tested-by` tests, then promote to `confirmed`. Until then it is tracked, not enforced. |
| REQ-EXCALIDRAW-870 | draft | 6 | 0 | unreviewed | Draft/baseline, not yet validated: review the contract, wire its `tested-by` tests, then promote to `confirmed`. Until then it is tracked, not enforced. |
| REQ-DATAMODEL-914 | confirmed | 1 | 0 | untested | Implemented but no `tested-by` member: write an acceptance test and tag it `# tested-by: <ID>`, or set `test_exempt: <reason>` in the frontmatter to acknowledge it intentionally and silence this signal. |
| REQ-DATAMODEL-915 | confirmed | 5 | 0 | untested | Implemented but no `tested-by` member: write an acceptance test and tag it `# tested-by: <ID>`, or set `test_exempt: <reason>` in the frontmatter to acknowledge it intentionally and silence this signal. |
| REQ-DATAMODEL-916 | confirmed | 1 | 0 | untested | Implemented but no `tested-by` member: write an acceptance test and tag it `# tested-by: <ID>`, or set `test_exempt: <reason>` in the frontmatter to acknowledge it intentionally and silence this signal. |
| REQ-DATAMODEL-920 | confirmed | 1 | 0 | untested | Implemented but no `tested-by` member: write an acceptance test and tag it `# tested-by: <ID>`, or set `test_exempt: <reason>` in the frontmatter to acknowledge it intentionally and silence this signal. |
| REQ-DATAMODEL-921 | confirmed | 1 | 0 | untested | Implemented but no `tested-by` member: write an acceptance test and tag it `# tested-by: <ID>`, or set `test_exempt: <reason>` in the frontmatter to acknowledge it intentionally and silence this signal. |
| REQ-DATAMODEL-922 | confirmed | 1 | 0 | untested | Implemented but no `tested-by` member: write an acceptance test and tag it `# tested-by: <ID>`, or set `test_exempt: <reason>` in the frontmatter to acknowledge it intentionally and silence this signal. |
| REQ-DATAMODEL-923 | confirmed | 1 | 0 | untested | Implemented but no `tested-by` member: write an acceptance test and tag it `# tested-by: <ID>`, or set `test_exempt: <reason>` in the frontmatter to acknowledge it intentionally and silence this signal. |
