"""Aplicación local del mini buscador académico."""

import argparse
from collections import Counter
from functools import partial
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address, IPv4Interface
import json
import mimetypes
from pathlib import Path
import subprocess
import sys
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from grafo import graph_svg, graph_url
from motor import RANKINGS, SearchEngine, WORDS, crawl, fold, local_file, ordered, snippet, tokenize


BASE = Path(__file__).resolve().parent
CORPUS = BASE / "corpus"
EXAMPLES = ("minería de datos", "agua urbana", "inflación", "patrimonio", "energía")
FACULTIES = (
    "Administración", "Arquitectura", "Artes", "Artes Plásticas y Audiovisuales",
    "Ciencias Agrícolas y Pecuarias", "Ciencias Biológicas", "Ciencias de la Computación",
    "Ciencias de la Comunicación", "Ciencias de la Electrónica", "Ciencias Físico Matemáticas",
    "Ciencias Políticas y Sociales", "Ciencias Químicas", "Contaduría Pública", "Cultura Física",
    "Derecho", "Economía", "Enfermería", "Estomatología", "Filosofía y Letras", "Ingeniería",
    "Ingeniería Química", "Lenguas", "Medicina", "Medicina Veterinaria y Zootecnia", "Psicología",
)


def doc_link(key):
    return "/corpus/" + quote(key)


def layout(title, content):
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | Doog</title><link rel="icon" href="/frontend/doog.svg" type="image/svg+xml">
<link rel="stylesheet" href="/estilo.css">
<script src="/frontend/floating-ui.js" defer></script>
<script src="/frontend/desplegables.js" defer></script>
<script src="/frontend/hero-gradient.js" defer></script></head>
<body><header class="site-header"><div class="shell header-inner">
<a class="brand" href="/">Doog</a>
<nav aria-label="Navegación principal"><a href="/">Buscar</a><a href="/grafo">Grafo</a>
<a href="/corpus/index.html">Corpus</a></nav></div></header>
<main class="shell">{content}</main>
</body></html>"""


def query_url(path, query, faculty, ranking, require_all):
    return path + "?" + urlencode({
        "q": query, "facultad": faculty, "orden": ranking, "todos": int(require_all)
    })


def highlight(text, query):
    terms = set(tokenize(query))
    parts = []
    position = 0
    for match in WORDS.finditer(text):
        if fold(match[0]) in terms:
            parts.extend((escape(text[position:match.start()]), "<mark>", escape(match[0]), "</mark>"))
            position = match.end()
    parts.append(escape(text[position:]))
    return "".join(parts)


def option(value, label, active):
    selected = " selected" if active else ""
    return f'<option value="{escape(value)}"{selected}>{escape(label)}</option>'


def comparison(matches, query, faculty, selected_ranking, require_all):
    lists = []
    for ranking in ("bm25", "pagerank", "mixed"):
        cards = []
        for hit in ordered(matches, ranking)[:10]:
            score = getattr(hit, ranking)
            precision = 6 if ranking == "pagerank" else 3
            cards.append(
                f'<li><a href="{doc_link(hit.document.key)}">{escape(hit.document.title)}</a>'
                f'<span class="score">{score:.{precision}f}</span></li>'
            )
        lists.append(
            f'<section class="ranking"><h2>{RANKINGS[ranking]}</h2><ol>{"".join(cards)}</ol></section>'
        )
    back = escape(query_url("/", query, faculty, selected_ranking, require_all))
    count = min(10, len(matches))
    summary = "Primera posición" if count == 1 else f"Primeras {count} posiciones"
    return f"""<div class="results-bar"><p>{summary}</p>
<a href="{back}">Volver a resultados</a></div>
<div class="rankings">{"".join(lists)}</div>
<p class="method">Los tres métodos ordenan las mismas coincidencias. BM25 puntúa el texto.
PageRank mide la importancia por enlaces en todo el corpus. Mixto pondera BM25 al 75 %
y PageRank al 25 %, después de dividir cada señal por su máximo entre las coincidencias.
Cada columna usa la escala de su propio método.</p>"""


def search_page(engine, params, compare=False):
    query = params.get("q", [""])[0].strip()[:250]
    faculty = params.get("facultad", [""])[0]
    ranking = params.get("orden", ["mixed"])[0]
    require_all = params.get("todos", ["0"])[0] == "1"
    if faculty not in engine.faculties:
        faculty = ""
    if ranking not in RANKINGS:
        ranking = "mixed"
    faculties = option("", "Todas las facultades", not faculty) + "".join(
        option(name, name, faculty == name) for name in sorted(engine.faculties, key=fold)
    )
    rankings = "".join(option(key, name, key == ranking) for key, name in RANKINGS.items())
    order_field = (
        f'<input type="hidden" name="orden" value="{ranking}">' if compare
        else f'<label>Orden<select name="orden">{rankings}</select></label>'
    )
    checked = " checked" if require_all else ""
    examples = "".join(
        f'<a class="chip" href="/?{urlencode({"q": example})}">{escape(example)}</a>'
        for example in EXAMPLES
    )
    form_action = "/comparar" if compare else "/"
    heading = "Comparar rankings" if compare else "Buscador Doog"
    intro = f"""<section class="hero search-hero"><div class="shell search-hero-inner">
<p class="eyebrow">Colección BUAP</p>
<h1>{heading}</h1>
<p>{len(engine.corpus.documents)} artículos · {len(engine.faculties)} facultades · Búsqueda local</p>
<form action="{form_action}" method="get" role="search">
<label class="sr-only" for="q">Palabras de búsqueda</label>
<div class="search-box"><input id="q" name="q" type="search" required maxlength="250"
placeholder="Busca un tema, por ejemplo minería de datos" value="{escape(query)}">
<button>Buscar</button></div>
<div class="filters"><label>Facultad<select name="facultad">{faculties}</select></label>
{order_field}
<label class="check"><input type="checkbox" name="todos" value="1"{checked}> Todos los términos</label></div>
</form></div></section>"""

    if not query:
        return layout(heading, intro + f'<section class="shell examples"><h2>Prueba una búsqueda</h2>{examples}</section>')
    matches = engine.search(query, faculty, require_all)
    if not matches:
        message = "Escribe al menos una palabra temática." if not tokenize(query) else "No se encontraron coincidencias."
        return layout(heading, intro + f'<section class="shell empty"><h2>{message}</h2>{examples}</section>')
    if compare:
        rankings_section = comparison(matches, query, faculty, ranking, require_all)
        return layout(heading, intro + f'<div class="shell">{rankings_section}</div>')

    compare_url = escape(query_url("/comparar", query, faculty, ranking, require_all))
    cards = []
    for hit in ordered(matches, ranking):
        doc = hit.document
        score = getattr(hit, ranking)
        precision = 6 if ranking in ("pagerank", "authority") else 3
        cards.append(f"""<article class="result">
<div class="result-meta"><span>{escape(doc.faculty)}</span>
<span>{RANKINGS[ranking]} <strong>{score:.{precision}f}</strong></span></div>
<h2><a href="{doc_link(doc.key)}">{escape(doc.title)}</a></h2>
<p>{highlight(snippet(doc, query), query)}</p></article>""")
    count_label = "1 resultado" if len(matches) == 1 else f"{len(matches)} resultados"
    return layout(heading, intro + f"""<section class="shell results">
<div class="results-bar"><p>{count_label}</p><a href="{compare_url}">Comparar rankings</a></div>
{"".join(cards)}</section>""")


def graph_details(engine, key):
    doc = engine.corpus.documents[key]
    outgoing = ", ".join(
        f'<a href="{doc_link(target)}">{escape(engine.corpus.documents[target].title)}</a>'
        for target in engine.corpus.graph[key]
    ) or "Sin enlaces"
    incoming = ", ".join(
        f'<a href="{doc_link(source)}">{escape(engine.corpus.documents[source].title)}</a>'
        for source in engine.incoming[key]
    ) or "Sin enlaces"
    return f"""<dl><dt>Facultad</dt><dd>{escape(doc.faculty)}</dd>
<dt>PageRank</dt><dd>{engine.pagerank[key]:.6f}</dd>
<dt>Hub HITS</dt><dd>{engine.hubs[key]:.6f}</dd>
<dt>Autoridad HITS</dt><dd>{engine.authorities[key]:.6f}</dd>
<dt>Entrantes</dt><dd>{incoming}</dd><dt>Salientes</dt><dd>{outgoing}</dd></dl>
<a href="{doc_link(key)}">Leer artículo</a>"""


def graph_list(engine, faculty):
    graph = engine.corpus.graph
    keys = [key for key, doc in engine.corpus.documents.items() if not faculty or doc.faculty == faculty]
    items = []
    for key in sorted(keys, key=lambda doc_id: (-engine.pagerank[doc_id], doc_id)):
        doc = engine.corpus.documents[key]
        items.append(f"""<details class="node" name="lecturas-del-grafo">
<summary><span>{escape(doc.title)}</span>
<span class="node-meta">{len(engine.incoming[key])} entradas · {len(graph[key])} salidas</span></summary>
{graph_details(engine, key)}</details>""")
    return f'<p class="graph-caption">{len(keys)} artículos ordenados por PageRank</p>{"".join(items)}'


def graph_page(engine, params):
    graph = engine.corpus.graph
    faculty = params.get("facultad", [""])[0]
    if faculty not in engine.faculties:
        faculty = ""
    view = "lista" if params.get("vista", [""])[0] == "lista" else "visual"
    article = params.get("articulo", [""])[0]
    doc = engine.corpus.documents.get(article)
    if not doc or doc.faculty != faculty:
        article = ""
    faculties = option("", "Todas las facultades", not faculty) + "".join(
        option(name, name, faculty == name) for name in sorted(engine.faculties, key=fold)
    )
    views = []
    for key, label in (("visual", "Vista visual"), ("lista", "Lista de artículos")):
        selected = ' aria-current="page"' if view == key else ""
        views.append(f'<a href="{escape(graph_url(faculty, view=key))}"{selected}>{label}</a>')

    if view == "lista":
        content = graph_list(engine, faculty)
    else:
        svg = graph_svg(engine, faculty, article)
        if faculty:
            details = (f'<section class="node graph-panel"><h2>{escape(doc.title)}</h2>'
                       f'{graph_details(engine, article)}</section>') if article else ""
            content = f"""<p class="graph-caption"><strong>{escape(faculty)}</strong> · {engine.faculties[faculty]} artículos.
Las flechas muestran los enlaces dentro de la facultad. Elige un nodo para ver sus referencias y puntuaciones.</p>
<div class="graph-visual" id="mapa-grafo"><div class="graph-map">{svg}</div>{details}</div>"""
        else:
            content = f"""<p class="graph-caption">Cada punto es un artículo. Su tamaño representa el PageRank.
Elige una facultad en el mapa o en el selector para ver el sentido de sus enlaces.</p>
<div class="graph-map graph-map-overview" tabindex="0" role="region" aria-label="Mapa general desplazable">{svg}</div>"""

    arcs = sum(map(len, graph.values()))
    return layout("Grafo", f"""<section class="graph-heading"><p class="eyebrow">Análisis de enlaces</p>
<h1>Grafo documental</h1><p>{len(graph)} nodos · {arcs} enlaces dirigidos ·
{len(engine.postings):,} términos en el índice</p></section>
<div class="results-bar graph-toolbar"><nav aria-label="Vistas del grafo">{"".join(views)}</nav>
<a href="/grafo.json">Ver grafo en JSON</a></div>
<form class="graph-filter" action="/grafo" method="get">
<input type="hidden" name="vista" value="{view}">
<label for="facultad-grafo">Facultad</label><select id="facultad-grafo" name="facultad">{faculties}</select>
<button type="submit">Aplicar</button></form>
{content}""")


def graph_json(engine):
    return json.dumps({
        "nodos": [
            {"id": key, "titulo": doc.title, "facultad": doc.faculty,
             "palabras": doc.word_count, "pagerank": engine.pagerank[key],
             "hub": engine.hubs[key], "autoridad": engine.authorities[key]}
            for key, doc in engine.corpus.documents.items()
        ],
        "enlaces": [
            {"origen": key, "destino": target}
            for key, targets in engine.corpus.graph.items() for target in targets
        ],
    }, ensure_ascii=False, indent=2)


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, engine, **kwargs):
        self.engine = engine
        super().__init__(*args, **kwargs)

    def do_GET(self):
        try:
            url = urlsplit(self.path)
        except ValueError:
            self.send_error(400)
            return
        if url.path in ("/", "/comparar"):
            self.respond(search_page(self.engine, parse_qs(url.query), url.path == "/comparar"))
        elif url.path == "/grafo":
            self.respond(graph_page(self.engine, parse_qs(url.query)))
        elif url.path == "/grafo.json":
            self.respond(graph_json(self.engine), "application/json")
        elif url.path in (
            "/estilo.css", "/frontend/floating-ui.js", "/frontend/desplegables.js",
            "/frontend/hero-gradient.js", "/frontend/doog.svg",
        ):
            self.serve_file(BASE / url.path.lstrip("/"))
        elif url.path.startswith("/corpus/"):
            relative = local_file(CORPUS, CORPUS, url.path.removeprefix("/corpus/"))
            if relative in self.engine.corpus.visited:
                self.serve_file(CORPUS / relative)
            else:
                self.send_error(404)
        else:
            self.send_error(404)

    def serve_file(self, path):
        try:
            self.respond(path.read_text(encoding="utf-8"), mimetypes.guess_type(path.name)[0] or "text/plain")
        except FileNotFoundError:
            self.send_error(404)

    def respond(self, content, content_type="text/html"):
        data = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class DoogServer(ThreadingHTTPServer):
    def __init__(self, address, handler, network):
        self.network = network
        super().__init__(address, handler)

    def verify_request(self, request, client_address):
        return self.network is None or IPv4Address(client_address[0]) in self.network


def lan_interface(value):
    if "/" not in value:
        raise argparse.ArgumentTypeError("indica la IPv4 y la máscara o el prefijo (por ejemplo, 192.168.1.20/24)")
    try:
        interface = IPv4Interface(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("se requiere una IPv4 con máscara o prefijo válidos") from error
    ip = interface.ip
    if ip.is_unspecified or ip.is_loopback or ip.is_multicast or interface.network.prefixlen == 0:
        raise argparse.ArgumentTypeError("usa la IPv4 y la máscara del adaptador conectado a la red local")
    return interface


def detect_lan_interface():
    if sys.platform != "win32":
        return None

    # Consultar las interfaces de Windows sin depender del idioma de ipconfig.
    command = """
    foreach ($adapter in [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
        if ($adapter.OperationalStatus -ne 'Up' -or
            $adapter.NetworkInterfaceType -notin ('Wireless80211', 'Ethernet', 'GigabitEthernet', 'FastEthernetT', 'FastEthernetFx')) {
            continue
        }
        $config = $adapter.GetIPProperties()
        $gateways = $config.GatewayAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' }
        foreach ($gateway in $gateways) {
            foreach ($ip in $config.UnicastAddresses) {
                if ($ip.Address.AddressFamily -eq 'InterNetwork') {
                    [Console]::WriteLine('{0}/{1} {2}', $ip.Address, $ip.IPv4Mask, $gateway.Address)
                }
            }
        }
    }
    """
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, encoding="ascii", errors="replace", timeout=5, check=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    for line in result.stdout.splitlines():
        try:
            address, gateway = line.split()
            interface = lan_interface(address)
            if IPv4Address(gateway) in interface.network:
                return interface
        except (argparse.ArgumentTypeError, ValueError):
            continue
    return None


def verify(engine):
    corpus = engine.corpus
    errors = []
    expected = Counter({f"Facultad de {name}": 20 for name in FACULTIES})
    if engine.faculties != expected:
        errors.append("Se esperan exactamente 500 artículos, 20 por cada una de las 25 facultades.")
    for name, count in sorted(engine.faculties.items(), key=lambda entry: fold(entry[0])):
        print(f"{name}: {count}")
    for key, doc in corpus.documents.items():
        if not 600 <= doc.word_count <= 800:
            errors.append(f"{key}: {doc.word_count} palabras")
    for source, target in corpus.broken:
        errors.append(f"Enlace roto: {source} → {target}")
    for file in sorted(CORPUS.rglob("*.html")):
        key = file.relative_to(CORPUS).as_posix()
        if file.name != "index.html" and key not in corpus.documents:
            errors.append(f"Documento sin indexar: {key}")
        elif key not in corpus.visited:
            errors.append(f"Página inaccesible desde el índice: {key}")
    counts = [doc.word_count for doc in corpus.documents.values()]
    if counts:
        print(f"Artículos: {len(counts)}. Palabras por artículo: {min(counts)}–{max(counts)}.")
    print(f"Enlaces: {sum(map(len, corpus.graph.values()))}. Términos: {len(engine.postings)}.")
    for error in errors:
        print(error, file=sys.stderr)
    return int(bool(errors))


def main():
    parser = argparse.ArgumentParser(description="Doog, mini buscador BUAP")
    parser.add_argument("--puerto", type=int, default=8000)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--verificar", action="store_true", help="valida el corpus y sus enlaces")
    operation.add_argument("--consulta", help="ejecuta una búsqueda desde la terminal")
    operation.add_argument("--red-local", type=lan_interface, metavar="IPV4/MÁSCARA",
                           help="elige manualmente la interfaz y la subred")
    operation.add_argument("--solo-local", action="store_true", help="escucha solo en este equipo")
    parser.add_argument("--orden", choices=RANKINGS, default="mixed")
    args = parser.parse_args()
    if not 1 <= args.puerto <= 65535:
        parser.error("el puerto debe estar entre 1 y 65535")
    engine = SearchEngine(crawl(CORPUS))
    if args.verificar:
        return verify(engine)
    if args.consulta is not None:
        matches = ordered(engine.search(args.consulta), args.orden)
        for number, hit in enumerate(matches[:10], 1):
            print(f"{number:2}. {getattr(hit, args.orden):.6f}  {hit.document.title}")
        print(f"{len(matches)} coincidencias.")
        return 0
    interface = None if args.solo_local else args.red_local or detect_lan_interface()
    host = str(interface.ip) if interface else "127.0.0.1"
    network = interface.network if interface else None
    try:
        server = DoogServer((host, args.puerto), partial(Handler, engine=engine), network)
    except OSError as error:
        parser.exit(1, f"No se pudo iniciar Doog en {host}:{args.puerto}: {error}\n")
    with server:
        url = f"http://{host}:{args.puerto}"
        print(f"Doog: {url}", flush=True)
        if network:
            print(f"Comparte {url} con el docente. Se permiten conexiones desde {network}.", flush=True)
        elif not args.solo_local:
            print("No se detectó una red local. Puedes elegirla con --red-local IPV4/MÁSCARA.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
