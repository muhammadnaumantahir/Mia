"""Combine numbered offline matches, Nina module metadata and online excerpts."""

import re
from urllib.parse import urlencode


def graph_results(graph, query):
    terms = set(re.findall(r"[a-z0-9]{3,}", query.lower())) - {
        "module",
        "the",
        "and",
        "nina",
        "where",
        "what",
        "does",
        "this",
        "how",
        "are",
        "from",
        "for",
    }
    ranked = []
    for module in graph.modules:
        name = module.name.rsplit(".", 1)[-1]
        symbols = " ".join(module.symbols)
        words = set(re.findall(r"[a-z0-9]+", (name + " " + symbols).lower()))
        score = len(words & terms) * 3 + len(terms & set(re.findall(r"[a-z0-9]+", module.name)))
        if score:
            ranked.append((score, module.name, module))
    matches = []
    for _, name, node in sorted(ranked, reverse=True)[:3]:
        imports = [d.target for d in graph.dependencies if d.source == name]
        users = [d.source for d in graph.dependencies if d.target == name]
        matches.append(
            f"Code Graph · {node.path}\nSymbols: {', '.join(node.symbols)}\nImports: {', '.join(imports)}\nUsed by: {', '.join(users)}"[
                :900
            ]
        )
    return matches


def web_url(query):
    return "https://en.wikipedia.org/w/api.php?" + urlencode(
        dict(
            action="query",
            generator="search",
            gsrsearch=query,
            gsrlimit=3,
            prop="extracts",
            exintro=1,
            explaintext=1,
            exchars=800,
            exlimit=3,
            format="json",
            formatversion=2,
        )
    )


def web_results(data):
    query = data.get("query")
    pages = query.get("pages") if isinstance(query, dict) else None
    if not isinstance(pages, list):
        return []
    matches = []
    for page in pages[:3]:
        if not isinstance(page, dict) or type(page.get("pageid")) is not int:
            continue
        title, excerpt = page.get("title"), page.get("extract")
        if isinstance(title, str) and isinstance(excerpt, str) and excerpt.strip():
            matches.append(
                f"Wikipedia · {title[:200]} · https://en.wikipedia.org/?curid={page['pageid']}\n{excerpt[:800]}"
            )
    return matches


def combined_items(*groups):
    items = []
    for i in range(4):
        for group in groups:
            if len(group) > i:
                item = re.sub(r"^\[\d+\] ", "", group[i])
                if item not in items:
                    items.append(item)
    return items[:6]


def combine(*groups):
    return "\n\n".join(f"[{n}] {item}" for n, item in enumerate(combined_items(*groups), 1))


def citation_warning(answer, count):
    """Check citation numbering only. Evidence relevance still requires human review."""
    available = {str(i) for i in range(1, count + 1)}
    cited = set(re.findall(r"\[(\d+)\]", answer))
    if cited - available:
        return "Citation warning: answer cites references outside the retrieved set.\n"
    if not cited:
        return "Citation warning: no numbered evidence references in the answer.\n"
    return ""
