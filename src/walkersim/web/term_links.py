"""Turns the words of the field on a page into links to their entries in "Orbital mechanics 101".

The templates and the sentences made in Python only write the words. base.html sends the finished text of a
page through `with_links`, so no page has to think of it. A word is a link where it comes first under a
heading, and not again before the next one.
"""

import re

from markupsafe import Markup, escape

from walkersim.web.orbital_mechanics import ENTRIES

PIECES = re.compile(r"(<[^>]*>)")
"""Tags, and the text between them. A template escapes every < and > in a text or a value."""
STARTS_PART = re.compile(r"<(?:h[1-6]|section|fieldset|details)\b")
WITHOUT_LINKS = re.compile(
    r"<(?P<name>a|button|h[1-6]|summary|legend|select|textarea|pre|code|svg|th|dl)\b"
    r"|<(?P<marked>\w+)(?:[^>]* class=\"(?:over|engineers|advanced|number)\"|[^>]* hidden)"
)
"""What is a link or a button itself, headings, names of fields, code, what is for engineers, and what
is not shown at first."""

ANCHORS = {term.lower(): entry.anchor for entry in ENTRIES for term in entry.terms}
TERMS = re.compile(
    rf"\b({'|'.join(re.escape(term) for term in sorted(ANCHORS, key=len, reverse=True))})s?\b", re.IGNORECASE
)
"""Any of the words, the longest first: "latitude band" goes before "latitude"."""


def with_links(text: str, own_anchor: str = "") -> Markup:
    """Return HTML, or a text that is escaped first, with links. `own_anchor` is the entry in which it stands,
    to which nothing in it leads."""
    linked = {own_anchor}

    def link(found: re.Match) -> str:
        anchor = ANCHORS[found[1].lower()]
        if anchor in linked:
            return found[0]
        linked.add(anchor)
        return f'<a class="term" href="#{anchor}">{found[0]}</a>'

    pieces = PIECES.split(str(escape(text)))
    skipped_tag, depth = "", 0  # the element without links that we are in, and how many of its name are open
    for number, piece in enumerate(pieces):
        is_tag = number % 2 == 1
        if is_tag and STARTS_PART.match(piece):
            linked = {own_anchor}
        if skipped_tag:
            depth += is_tag and re.match(rf"<{skipped_tag}\b", piece) is not None
            depth -= is_tag and piece.startswith(f"</{skipped_tag}>")
            if depth == 0:
                skipped_tag = ""
        elif is_tag:
            if skipped := WITHOUT_LINKS.match(piece):
                skipped_tag, depth = skipped["name"] or skipped["marked"], 1
        else:
            pieces[number] = TERMS.sub(link, piece)
    return Markup("".join(pieces))
