"""Recorrido del corpus local, índice invertido y algoritmos de ranking."""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from html.parser import HTMLParser
from math import log1p, sqrt
from pathlib import Path
import re
from unicodedata import normalize
from urllib.parse import unquote, urlsplit


WORDS = re.compile(r"[^\W_]+")
STOPWORDS = set("""
a al ante como con contra cual cuando de del desde donde durante e el ella ellas
ellos en entre era es esa esas ese eso esos esta estas este esto estos fue ha
hace hasta hay la las le les lo los mas me mi mientras muy ni o os para pero
por porque que quien se sea segun ser si sin sobre son su sus te tiene tu un
una unas uno unos y ya yo
""".split())


def fold(text):
    # La tilde de la ñ distingue una letra, las tildes de las vocales no.
    return normalize("NFC", normalize("NFD", text.casefold()).translate({
        ord("\N{COMBINING ACUTE ACCENT}"): None,
        ord("\N{COMBINING DIAERESIS}"): None,
    }))


def tokenize(text):
    return [word for word in WORDS.findall(fold(text)) if word not in STOPWORDS]


def local_file(root, base, href):
    """Resuelve un enlace HTML dentro del corpus, sin acceso a la red."""
    try:
        target = urlsplit(href)
        path = unquote(target.path)
        if target.scheme or target.netloc or not path or "\\" in path:
            return None
        if not path.lower().endswith(".html"):
            return None
        parent = root if path.startswith("/") else base
        return (parent / path.lstrip("/")).resolve().relative_to(root).as_posix()
    except (ValueError, OSError, RuntimeError):
        return None


class CorpusHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.faculty = ""
        self.hrefs = []
        self.title = []
        self.paragraphs = []
        self.in_title = False
        self.in_article = False
        self.paragraph = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name") == "faculty":
            self.faculty = (attrs.get("content") or "").strip()
        elif tag == "a" and attrs.get("href"):
            self.hrefs.append(attrs["href"])
        elif tag == "title":
            self.in_title = True
        elif tag == "article":
            self.in_article = True
        elif tag == "p" and self.in_article:
            self.paragraph = []

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "article":
            self.in_article = False
        elif tag == "p" and self.paragraph is not None:
            paragraph = " ".join("".join(self.paragraph).split())
            if paragraph:
                self.paragraphs.append(paragraph)
            self.paragraph = None

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        if self.paragraph is not None:
            self.paragraph.append(data)


@dataclass(frozen=True)
class Document:
    key: str
    title: str
    faculty: str
    paragraphs: tuple[str, ...]

    @property
    def word_count(self):
        return sum(len(WORDS.findall(paragraph)) for paragraph in self.paragraphs)


@dataclass
class Crawl:
    documents: dict[str, Document]
    graph: dict[str, tuple[str, ...]]
    visited: set[str]
    broken: list[tuple[str, str]]


def crawl(root: Path, seed="index.html"):
    root = root.resolve()
    queue = deque([seed])
    seen = {seed}
    visited = set()
    documents = {}
    links = {}
    broken = []
    while queue:
        key = queue.popleft()
        path = root / key
        if not path.is_file():
            if key == seed:
                raise FileNotFoundError(path)
            continue
        parser = CorpusHTML()
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
        visited.add(key)
        links[key] = set()
        for href in parser.hrefs:
            target = local_file(root, path.parent, href)
            if target is None or target == key:
                continue
            if not (root / target).is_file():
                broken.append((key, target))
                continue
            links[key].add(target)
            if target not in seen:
                queue.append(target)
                seen.add(target)
        if parser.faculty and parser.paragraphs:
            title = " ".join("".join(parser.title).split()) or path.stem
            documents[key] = Document(key, title, parser.faculty, tuple(parser.paragraphs))

    graph = {key: tuple(sorted(links[key] & documents.keys())) for key in documents}
    return Crawl(documents, graph, visited, broken)


def reverse_links(graph):
    incoming = {key: [] for key in graph}
    for source, targets in graph.items():
        for target in targets:
            incoming[target].append(source)
    return incoming


def pagerank(graph, damping=0.85, tolerance=1e-10, iterations=200):
    count = len(graph)
    if not count:
        return {}
    ranks = dict.fromkeys(graph, 1 / count)
    for _ in range(iterations):
        dangling = sum(ranks[key] for key, targets in graph.items() if not targets)
        updated = dict.fromkeys(graph, (1 - damping + damping * dangling) / count)
        for key, targets in graph.items():
            if targets:
                share = damping * ranks[key] / len(targets)
                for target in targets:
                    updated[target] += share
        if sum(abs(updated[key] - ranks[key]) for key in graph) < tolerance:
            return updated
        ranks = updated
    return ranks


def unit(scores):
    norm = sqrt(sum(score**2 for score in scores.values()))
    return {key: score / norm for key, score in scores.items()} if norm else scores


def hits(graph, tolerance=1e-10, iterations=500):
    if not graph:
        return {}, {}
    incoming = reverse_links(graph)
    hubs = dict.fromkeys(graph, 1 / sqrt(len(graph)))
    authorities = dict.fromkeys(graph, 0.0)
    for _ in range(iterations):
        next_authorities = unit({
            key: sum(hubs[source] for source in incoming[key]) for key in graph
        })
        next_hubs = unit({
            key: sum(next_authorities[target] for target in targets)
            for key, targets in graph.items()
        })
        delta = sum(
            abs(next_hubs[key] - hubs[key]) + abs(next_authorities[key] - authorities[key])
            for key in graph
        )
        hubs, authorities = next_hubs, next_authorities
        if delta < tolerance:
            break
    return hubs, authorities


@dataclass(frozen=True)
class Match:
    document: Document
    bm25: float
    pagerank: float
    mixed: float
    authority: float


RANKINGS = {
    "mixed": "Mixto",
    "bm25": "BM25",
    "pagerank": "PageRank",
    "authority": "HITS (autoridad)",
}


def ordered(matches, ranking):
    return sorted(matches, key=lambda hit: (-getattr(hit, ranking), -hit.bm25, hit.document.key))


class SearchEngine:
    def __init__(self, corpus):
        self.corpus = corpus
        self.incoming = reverse_links(corpus.graph)
        self.pagerank = pagerank(corpus.graph)
        self.hubs, self.authorities = hits(corpus.graph)
        self.faculties = Counter(doc.faculty for doc in corpus.documents.values())
        self.postings = defaultdict(dict)
        self.lengths = {}
        for key, doc in corpus.documents.items():
            terms = tokenize(" ".join((doc.title, *doc.paragraphs)))
            self.lengths[key] = len(terms)
            for term, count in Counter(terms).items():
                self.postings[term][key] = count
        self.average_length = sum(self.lengths.values()) / max(len(self.lengths), 1)

    def search(self, query, faculty="", require_all=False):
        terms = list(dict.fromkeys(tokenize(query)))
        count = len(self.lengths)
        bm25 = defaultdict(float)
        coverage = Counter()
        k1, b = 1.2, 0.75
        for term in terms:
            postings = self.postings.get(term, {})
            df = len(postings)
            if not df:
                continue
            idf = log1p((count - df + 0.5) / (df + 0.5))
            for key, tf in postings.items():
                doc = self.corpus.documents[key]
                if faculty and doc.faculty != faculty:
                    continue
                length_factor = 1 - b + b * self.lengths[key] / self.average_length
                bm25[key] += idf * tf * (k1 + 1) / (tf + k1 * length_factor)
                coverage[key] += 1

        candidates = {
            key: score for key, score in bm25.items()
            if not require_all or coverage[key] == len(terms)
        }
        if not candidates:
            return []
        top_bm25 = max(candidates.values())
        top_pr = max(self.pagerank[key] for key in candidates)
        return [
            Match(self.corpus.documents[key], score, self.pagerank[key],
                  0.75 * score / top_bm25 + 0.25 * self.pagerank[key] / top_pr,
                  self.authorities[key])
            for key, score in candidates.items()
        ]


def snippet(document, query, limit=240):
    terms = set(tokenize(query))
    paragraph = max(document.paragraphs, key=lambda text: len(terms & set(tokenize(text))))
    words = list(WORDS.finditer(paragraph))
    first = next((match.start() for match in words if fold(match[0]) in terms), 0)
    start = 0 if first < limit // 2 else paragraph.rfind(" ", 0, first - 35) + 1
    end = len(paragraph)
    if end - start > limit:
        end = paragraph.rfind(" ", start, start + limit)
        if end <= start:
            end = start + limit
    return ("…" if start else "") + paragraph[start:end] + ("…" if end < len(paragraph) else "")
