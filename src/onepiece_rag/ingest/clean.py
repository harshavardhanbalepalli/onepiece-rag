"""Turn raw wikitext into clean, citable sections.

Order matters:
  1. Remove noise nodes from the parse tree (templates, <ref>, comments,
     File/Category links). Must happen BEFORE strip_code(): afterwards an
     image link is just innocent-looking text and can't be told apart.
  2. Split at EVERY heading (ADR 004-ish choice "leaf sections"):
     text between two consecutive headings belongs only to the first one,
     so each paragraph is stored exactly once. A heading stack gives the
     full path ("Past > Childhood") for citations.
  3. strip_code() each section and normalise whitespace.
"""

import re

import mwparserfromhell as mw
from mwparserfromhell.nodes import Comment, Heading, Tag, Template, Wikilink

NOISE_TAGS = {"ref", "references", "gallery"}
NOISE_LINK_PREFIXES = ("file:", "image:", "category:")
SKIP_HEADINGS = {"References", "External Links", "Site Navigation", "Gallery"}
LEAD_HEADING = "Introduction"   # name for text before the first heading


def _is_noise(node) -> bool:
    if isinstance(node, (Template, Comment)):
        return True
    if isinstance(node, Tag) and str(node.tag).strip().lower() in NOISE_TAGS:
        return True
    return isinstance(node, Wikilink) and str(node.title).strip().lower().startswith(NOISE_LINK_PREFIXES)


def remove_noise(code: mw.wikicode.Wikicode) -> None:
    """Delete noise nodes in place. Collect first, then remove, because
    removing while iterating a tree is a classic bug."""
    for node in list(code.ifilter(recursive=True, matches=_is_noise)):
        try:
            code.remove(node)
        except ValueError:
            pass  # already gone: it was nested inside a node we removed earlier


def _normalise(text: str) -> str:
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def split_sections(wikitext: str) -> list[dict]:
    code = mw.parse(wikitext)
    remove_noise(code)

    sections: list[dict] = []
    stack: list[tuple[int, str]] = []   # (level, heading) of the current path
    buffer: list = []                   # nodes belonging to the current section

    def flush() -> None:
        path = [h for _, h in stack] or [LEAD_HEADING]
        if not any(h in SKIP_HEADINGS for h in path):
            text = _normalise(mw.parse("".join(map(str, buffer))).strip_code())
            if text:
                sections.append({"heading": path[-1], "path": " > ".join(path), "text": text})
        buffer.clear()

    for node in code.nodes:
        if isinstance(node, Heading):
            flush()
            title = _normalise(node.title.strip_code())
            while stack and stack[-1][0] >= node.level:   # pop siblings / deeper levels
                stack.pop()
            stack.append((node.level, title))
        else:
            buffer.append(node)
    flush()
    return sections
