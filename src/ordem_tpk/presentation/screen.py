"""HTML blocks for the projector: big type, high contrast, every text escaped.

Colors are set here rather than taken from the Streamlit theme, so the page reads the same on
a light or dark browser and on a washed-out projector. Sizes: main numbers 72 px,
headings 44 px, body 28 px, the smallest text 24 px.
"""

from collections.abc import Sequence
from html import escape

from ordem_tpk.presentation.cards import Card

TEXT_COLOR = "#f5f7fa"

PAGE_CSS = """
<style>
.stApp { background: #0d1117; color: #f5f7fa; }
[data-testid="stToolbar"], footer { display: none; }
.block-container { max-width: 1500px; padding-top: 1.5rem; }
.op-top { display: flex; justify-content: space-between; gap: 24px;
  font-size: 24px; color: #c9d1d9; }
.op-stage { font-size: 44px; font-weight: 800; color: #ffffff; margin: 4px 0 12px; }
.op-text { font-size: 28px; line-height: 1.4; color: #f5f7fa; margin: 8px 0; }
.op-small { font-size: 24px; line-height: 1.4; color: #c9d1d9; margin: 8px 0; }
.op-row { display: flex; flex-wrap: wrap; gap: 20px; margin: 12px 0; }
.op-figure { background: #161b22; border: 2px solid #30363d; border-radius: 14px;
  padding: 14px 24px; min-width: 320px; flex: 1; }
.op-big { font-size: 72px; font-weight: 800; line-height: 1.05; }
.op-caption { font-size: 26px; color: #d0d7de; }
.op-card { background: #161b22; border: 2px solid #30363d; border-radius: 12px;
  padding: 12px 18px; min-width: 260px; }
.op-card-heading { font-size: 28px; font-weight: 700; color: #ffffff; }
.op-card-line { font-size: 24px; color: #d0d7de; }
.op-strip { font-size: 24px; color: #f5f7fa; background: #161b22; border-radius: 10px;
  padding: 8px 16px; margin: 8px 0; }
.op-notice { font-size: 26px; color: #f5f7fa; background: #2b2410;
  border-left: 8px solid #ffd43b; border-radius: 6px; padding: 12px 18px; margin: 12px 0; }
.op-list { font-size: 28px; line-height: 1.5; color: #f5f7fa; }
table.op-table { border-collapse: collapse; font-size: 28px; color: #f5f7fa; margin: 12px 0; }
table.op-table th, table.op-table td { border: 2px solid #30363d; padding: 10px 18px; }
table.op-table th { background: #161b22; }
div.stButton > button { min-height: 64px; padding: 8px 36px; }
div.stButton > button p { font-size: 28px; font-weight: 700; }
</style>
"""


def top_bar(left: str, right: str) -> str:
    """Encounter name on the left, step counter on the right.

    >>> "Passo 1 de 19" in top_bar("Encontro 1 de 3", "Passo 1 de 19")
    True
    """
    return f'<div class="op-top"><span>{escape(left)}</span><span>{escape(right)}</span></div>'


def stage_title(text: str) -> str:
    """The stage heading.

    >>> stage_title("O livro diz")
    '<div class="op-stage">O livro diz</div>'
    """
    return f'<div class="op-stage">{escape(text)}</div>'


def text_block(text: str, small: bool = False) -> str:
    """A paragraph at body size, or at the smallest size for side notes.

    >>> text_block("a < b", small=True)
    '<div class="op-small">a &lt; b</div>'
    """
    css = "op-small" if small else "op-text"
    return f'<div class="{css}">{escape(text)}</div>'


def big_figure(value: str, caption: str, color: str = TEXT_COLOR) -> str:
    """A main number (or word) in large type with its caption below.

    >>> "72%" in big_figure("72%", "TPK")
    True
    """
    return (
        f'<div class="op-figure"><div class="op-big" style="color: {escape(color)}">'
        f'{escape(value)}</div><div class="op-caption">{escape(caption)}</div></div>'
    )


def row(blocks: Sequence[str]) -> str:
    """Blocks side by side, wrapping on narrow screens; blocks are already-built HTML.

    >>> row(["<b>x</b>"])
    '<div class="op-row"><b>x</b></div>'
    """
    return f'<div class="op-row">{"".join(blocks)}</div>'


def card(content: Card) -> str:
    """One party or threat card.

    >>> "PV 39" in card(Card("Combatente · NEX 15%", ("PV 39 · Defesa 17",)))
    True
    """
    lines = "".join(f'<div class="op-card-line">{escape(line)}</div>' for line in content.lines)
    heading = f'<div class="op-card-heading">{escape(content.heading)}</div>'
    return f'<div class="op-card">{heading}{lines}</div>'


def strip(items: Sequence[str]) -> str:
    """Earlier answers of this encounter in one line; empty when there are none.

    >>> strip([]), strip(["Livro: Equilibrado", "Modelo: 88%"])
    ('', '<div class="op-strip">Livro: Equilibrado · Modelo: 88%</div>')
    """
    if not items:
        return ""
    return f'<div class="op-strip">{escape(" · ".join(items))}</div>'


def notice(text: str) -> str:
    """A highlighted warning, e.g. the model file is missing.

    >>> notice("Sem modelo")
    '<div class="op-notice">Sem modelo</div>'
    """
    return f'<div class="op-notice">{escape(text)}</div>'


def bullet_list(lines: Sequence[str]) -> str:
    """Lines as a bulleted list at body size.

    >>> bullet_list(["a"])
    '<ul class="op-list"><li>a</li></ul>'
    """
    items = "".join(f"<li>{escape(line)}</li>" for line in lines)
    return f'<ul class="op-list">{items}</ul>'


def table(columns: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """A plain table in large type.

    >>> table(["A"], [["1"]])
    '<table class="op-table"><tr><th>A</th></tr><tr><td>1</td></tr></table>'
    """
    head = "".join(f"<th>{escape(column)}</th>" for column in columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in cells) + "</tr>" for cells in rows
    )
    return f'<table class="op-table"><tr>{head}</tr>{body}</table>'
