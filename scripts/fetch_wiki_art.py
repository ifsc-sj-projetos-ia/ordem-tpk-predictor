"""Download the threat and iconic agent portraits from the official wiki (docs/adr/0006).

Asks the wiki's MediaWiki API for each image's URL, downloads it, crops a square biased toward
the face, writes a 512 px webp under web/public/art/ and regenerates docs/creditos-artes.md.
Re-running skips images already on disk (``--force`` downloads them again); the credits always
list every image on disk.

Usage:
    uv run python scripts/fetch_wiki_art.py [--force]
"""

import argparse
import io
import json
import time
import urllib.parse
import urllib.request
from collections.abc import Mapping
from pathlib import Path

from PIL import Image

API = "https://ordemparanormal.fandom.com/api.php"
WIKI = "https://ordemparanormal.fandom.com/wiki/"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36"
)
# Sequential requests with a pause, to be gentle with the wiki.
REQUEST_DELAY_S = 0.5
SIDE_PX, WEBP_QUALITY = 512, 80
ART_DIR = Path("web/public/art")
CREDITS = Path("docs/creditos-artes.md")

# threat id -> (wiki page, image file). Rulebook art first; ids are the catalog's
# (livro/creatures.yaml). Threats without a page of their own are left out, never replaced by
# another creature's art: bandit, thug, mercenary_soldier, assassin, mercenary_commander,
# police_officer, elite_police_officer, police_chief, feral_hog, jaguar, anaconda.
THREAT_ART: Mapping[str, tuple[str, str]] = {
    "flesh_aberration": ("Aberração de Carne", "Arte Aberração de Carne no Livro de Regras.png"),
    "blood_lady": (
        "Dama de Sangue",
        "Arte da Dama de Sangue em Os Espinhos da Aurora Escarlate.png",
    ),
    "drowned_woman": ("Mulher Afogada", "Arte Conceitual da Mulher Afogada.jpeg"),
    "blood_zombie": ("Zumbis de Sangue", "Arte do Zumbi de Sangue em Sobrevivendo ao Horror.png"),
    "bestial_blood_zombie": ("Zumbis de Sangue", "Arte Zumbi de Sangue Bestial em Hexatombe.png"),
    "rooted_one": ("Enraizados", "Arte do Enraizado no livro de regras.png"),
    "sludge_skeleton": ("Esqueletos de Lodo", "Arte do Esqueleto de Lodo no livro de regras.png"),
    "succ": ("Succ", "Arte do Succ no Livro de Regras.png"),
    "existed_one": ("Existidos e Lembrados", "Arte do Existido no livro de regras.png"),
    "remembered_one": ("Existidos e Lembrados", "Arte do Lembrado no Livro de Regras.png"),
    "apparition": ("Vultos", "Arte do Vulto no Livro de Regras.png"),
    "anarchic": ("Anárquicos", "Arte do Anárquico no livro de regras.png"),
    "uncontrolled_anarchic": (
        "Anárquicos",
        "Arte do Anárquico Descontrolado no livro de regras.png",
    ),
    "cyborg": ("Ciborgue", "Arte do Ciborgue no Livro de Regras de Ordem Paranormal.png"),
    "energy_disturbed": ("Perturbados de Energia", "Lineart Perturbado de Energia.jpg"),
    "guard_dog": ("Cães de Guarda", "Miniatura Cão de Guarda em Vendeta Oculta.png"),
    "caiman": ("Jacarés", "Miniatura Jacaré em Vendeta Oculta.png"),
}

# agent id -> (wiki page, image file); the ids are the portraits configs/presets/ points at.
AGENT_ART: Mapping[str, tuple[str, str]] = {
    "joui_jouki": ("Joui Jouki", "Arte Promocional Joui Jouki em Desconjuração.png"),
    "arthur_cervero": ("Arthur Cervero", "Banner Arthur Cervero em Desconjuração.png"),
    "dante": ("Dante", "Arte promocional de Dante em Desconjuração.jpg"),
    "cesar_cohen": ("Cesar Oliveira Cohen", "Arte promocional de Kaiser em Desconjuração.jpg"),
    "elizabeth_webber": (
        "Elizabeth Webber",
        "Arte promocional de Elizabeth Webber em Desconjuração.jpg",
    ),
    "thiago_fritz": ("Thiago Fritz", "Portrait Thiago Fritz em Desconjuração.png"),
    "rubens_naluti": ("Rubens Naluti", "Rubens Naluti Calamidade.jpg"),
    "antonio_pontevedra": ("Antônio Pontevedra", "Antônio Pontevedra.jpg"),
    "carina_leone": ("Carina Leone", "Carina Leone.jpg"),
}

CREDITS_HEADER = """\
# Créditos das artes

Retratos da [wiki oficial de Ordem Paranormal](https://ordemparanormal.fandom.com), usados com
permissão neste projeto escolar (ADR 0006). Arquivo gerado por `scripts/fetch_wiki_art.py`; não
edite à mão.

"""


def http_get(url: str) -> bytes:
    """The body of ``url``, after the polite pause between requests."""
    time.sleep(REQUEST_DELAY_S)
    # The image host only serves files to requests coming from the wiki's own pages.
    headers = {"User-Agent": USER_AGENT, "Referer": "https://ordemparanormal.fandom.com/"}
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        body: bytes = response.read()
    return body


def image_url(file_name: str) -> str:
    """The original image URL of a wiki file, from the MediaWiki API."""
    query = {
        "action": "query",
        "titles": f"File:{file_name}",
        "prop": "imageinfo",
        "iiprop": "url",
        "format": "json",
    }
    answer = json.loads(http_get(f"{API}?{urllib.parse.urlencode(query)}"))
    (page,) = answer["query"]["pages"].values()
    if "imageinfo" not in page:
        raise ValueError(f"wiki file {file_name!r} not found; expected an existing image")
    url: str = page["imageinfo"][0]["url"]
    return url


def square_portrait(original: bytes) -> Image.Image:
    """A SIDE_PX square of the image, centered across and taken from the top."""
    image = Image.open(io.BytesIO(original)).convert("RGB")
    width, height = image.size
    side = min(width, height)
    left = (width - side) // 2
    # shortcut: faces sit near the top of the wiki's full-body art, so a tall image keeps its
    # top square instead of looking for the face.
    box = (left, 0, left + side, side)
    return image.crop(box).resize((SIDE_PX, SIDE_PX), Image.Resampling.LANCZOS)


def fetch_portrait(file_name: str, out: Path, force: bool) -> str:
    """Write the portrait of ``file_name`` to ``out`` unless it is there; its source URL."""
    url = image_url(file_name)
    if out.exists() and not force:
        return url
    out.parent.mkdir(parents=True, exist_ok=True)
    square_portrait(http_get(url)).save(out, "WEBP", quality=WEBP_QUALITY, method=6)
    return url


def credit_line(kind: str, art_id: str, page: str, url: str) -> str:
    """One credits line: the file, its wiki page and the image URL."""
    page_url = WIKI + urllib.parse.quote(page.replace(" ", "_"))
    return f"- `art/{kind}/{art_id}.webp`: página [{page}]({page_url}), imagem <{url}>"


def fetch_group(kind: str, art: Mapping[str, tuple[str, str]], force: bool) -> list[str]:
    """Fetch every portrait of one group; the credit lines of those on disk."""
    lines = []
    for art_id, (page, file_name) in art.items():
        out = ART_DIR / kind / f"{art_id}.webp"
        try:
            url = fetch_portrait(file_name, out, force)
        except (OSError, ValueError) as error:
            print(f"falhou {kind}/{art_id} ({file_name}): {error}")
            continue
        if out.exists():
            lines.append(credit_line(kind, art_id, page, url))
    return lines


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--force", action="store_true", help="download images on disk again")
    force = parser.parse_args(argv).force
    sections = {
        "Ameaças": fetch_group("threats", THREAT_ART, force),
        "Agentes icônicos": fetch_group("agents", AGENT_ART, force),
    }
    body = "".join(
        f"## {title}\n\n" + "\n".join(lines) + "\n\n" for title, lines in sections.items()
    )
    CREDITS.write_text(CREDITS_HEADER + body.rstrip() + "\n", encoding="utf-8")
    total = sum(len(lines) for lines in sections.values())
    print(f"{total} de {len(THREAT_ART) + len(AGENT_ART)} retratos em {ART_DIR}; {CREDITS}")


if __name__ == "__main__":
    main()
