"""Extract the rulebook PDF to one text file per page, for searching only.

Output stays under livro/ (gitignored). Extracted text is a search index, never a source of
rule numbers: every number is checked against the PDF page (see CLAUDE.md "Rulebook").

Usage:
    uv run python scripts/extract_rulebook_text.py livro/rulebook.pdf livro/text
"""

import sys
from pathlib import Path

from pypdf import PdfReader


def page_filename(page_number: int) -> str:
    """Name a page file so a plain sort keeps book order.

    >>> page_filename(7)
    'page-0007.txt'
    """
    return f"page-{page_number:04d}.txt"


def extract_pages(pdf_path: Path, out_dir: Path) -> int:
    """Write each page's text to ``out_dir`` and return the page count.

    >>> extract_pages(Path("livro/rulebook.pdf"), Path("livro/text"))  # doctest: +SKIP
    300
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(pdf_path)
    for number, page in enumerate(reader.pages, start=1):
        (out_dir / page_filename(number)).write_text(page.extract_text() or "")
    return len(reader.pages)


def main(argv: list[str]) -> None:
    if len(argv) != 2:  # noqa: PLR2004 - exactly two CLI arguments
        raise SystemExit(f"expected <pdf> <out_dir>, got {argv!r}")
    pdf_path, out_dir = Path(argv[0]), Path(argv[1])
    count = extract_pages(pdf_path, out_dir)
    print(f"{count} pages extracted to {out_dir}")


if __name__ == "__main__":
    main(sys.argv[1:])
