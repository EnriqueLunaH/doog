"""Representación SVG de los nodos y enlaces que obtuvo el crawler."""

from collections import defaultdict
from html import escape
from math import cos, hypot, pi, sin, sqrt, tau
from textwrap import wrap
from urllib.parse import urlencode

from motor import fold


def graph_url(faculty="", article="", view="visual"):
    params = {}
    if view == "lista":
        params["vista"] = view
    if faculty:
        params["facultad"] = faculty
    if article:
        params["articulo"] = article
    return "/grafo?" + urlencode(params) if params else "/grafo"


def overview_svg(groups, graph, ranks):
    positions = {}
    tiles, nodes = [], []
    highest_rank = max(ranks.values(), default=1)
    columns = min(5, len(groups)) or 1
    for index, (faculty, keys) in enumerate(groups.items()):
        x, y = (index % columns) * 206, (index // columns) * 146
        label = faculty.removeprefix("Facultad de ")
        title = "".join(
            f'<tspan x="{x + 16}" y="{y + 24 + line * 15}">{escape(text)}</tspan>'
            for line, text in enumerate(wrap(label, 25))
        )
        hue = round((205 + index * 137.508) % 360)
        tiles.append(
            f'<a href="{escape(graph_url(faculty))}" aria-label="{escape(faculty)}, {len(keys)} artículos">'
            f'<rect x="{x + 4}" y="{y + 4}" width="198" height="138" rx="10"/>'
            f'<text>{title}</text></a>'
        )
        for number, key in enumerate(keys):
            cx, cy = x + 31 + (number % 5) * 36, y + 57 + (number // 5) * 22
            positions[key] = (cx, cy, faculty)
            radius = 3.4 + 3.4 * sqrt(ranks[key] / highest_rank)
            nodes.append(f'<circle cx="{cx}" cy="{cy}" r="{radius:.2f}" style="--hue:{hue}"/>')

    local, cross = [], []
    for source, targets in graph.items():
        x1, y1, faculty = positions[source]
        for target in targets:
            x2, y2, other_faculty = positions[target]
            paths = local if faculty == other_faculty else cross
            paths.append(f"M{x1} {y1}L{x2} {y2}")
    rows = max(1, (len(groups) + columns - 1) // columns)
    return f"""<svg class="graph-overview" viewBox="0 0 {columns * 206} {rows * 146}"
aria-label="Mapa de los artículos agrupados por facultad">
<g class="graph-tiles">{"".join(tiles)}</g>
<g class="graph-edges" aria-hidden="true"><path class="cross" d="{"".join(cross)}"/>
<path d="{"".join(local)}"/></g>
<g class="graph-overview-nodes" aria-hidden="true">{"".join(nodes)}</g></svg>"""


def faculty_svg(engine, faculty, keys, article):
    graph = engine.corpus.graph
    documents = engine.corpus.documents
    highest_rank = max(engine.pagerank[key] for key in keys)
    positions = {}
    for index, key in enumerate(keys):
        angle = tau * index / len(keys) - pi / 2
        radius = 9 + 8 * sqrt(engine.pagerank[key] / highest_rank)
        positions[key] = (280 + 212 * cos(angle), 260 + 212 * sin(angle), radius)

    edges, highlighted, nodes = [], [], []
    for source, (x1, y1, r1) in positions.items():
        for target in graph[source]:
            if target not in positions:
                continue
            x2, y2, r2 = positions[target]
            distance = hypot(x2 - x1, y2 - y1)
            dx, dy = (x2 - x1) / distance, (y2 - y1) / distance
            # Dos curvas distintas mantienen visibles los enlaces recíprocos.
            bend = min(distance * .16, 28) if source in graph[target] else 0
            path = (f"M{x1 + dx * (r1 + 2):.1f} {y1 + dy * (r1 + 2):.1f} "
                    f"Q{(x1 + x2) / 2 - dy * bend:.1f} {(y1 + y2) / 2 + dx * bend:.1f} "
                    f"{x2 - dx * (r2 + 4):.1f} {y2 - dy * (r2 + 4):.1f}")
            active = article in (source, target)
            marker = "flecha-activa" if active else "flecha"
            (highlighted if active else edges).append(f'<path d="{path}" marker-end="url(#{marker})"/>')
        title = escape(documents[source].title)
        url = escape(graph_url(faculty, source)) + "#mapa-grafo"
        current = ' aria-current="true"' if source == article else ""
        nodes.append(
            f'<a href="{url}" aria-label="{title}"{current}><title>{title}</title>'
            f'<circle class="graph-node-target" cx="{x1:.1f}" cy="{y1:.1f}" r="22"/>'
            f'<circle class="graph-node-dot" cx="{x1:.1f}" cy="{y1:.1f}" r="{r1:.1f}"/></a>'
        )

    idle_class = "graph-edges dimmed" if article else "graph-edges"
    return f"""<svg class="graph-faculty" viewBox="0 0 560 520" aria-label="Artículos de {escape(faculty)}">
<defs>
<marker id="flecha" markerWidth="6" markerHeight="6" refX="6" refY="3" orient="auto" markerUnits="userSpaceOnUse">
<path d="M0 0L6 3L0 6z" class="graph-arrow"/></marker>
<marker id="flecha-activa" markerWidth="8" markerHeight="8" refX="8" refY="4" orient="auto" markerUnits="userSpaceOnUse">
<path d="M0 0L8 4L0 8z" class="graph-arrow-active"/></marker>
</defs>
<g class="{idle_class}" aria-hidden="true">{"".join(edges)}</g>
<g class="graph-edges active" aria-hidden="true">{"".join(highlighted)}</g>
<g class="graph-article-nodes">{"".join(nodes)}</g></svg>"""


def graph_svg(engine, faculty, article):
    if faculty:
        keys = sorted(key for key, doc in engine.corpus.documents.items() if doc.faculty == faculty)
        return faculty_svg(engine, faculty, keys, article)

    groups = defaultdict(list)
    for key, doc in sorted(engine.corpus.documents.items()):
        groups[doc.faculty].append(key)
    return overview_svg(dict(sorted(groups.items(), key=lambda item: fold(item[0]))),
                        engine.corpus.graph, engine.pagerank)
