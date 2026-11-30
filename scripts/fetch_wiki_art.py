"""Download the threat and iconic agent portraits and the element symbols from the official wiki
(docs/adr/0006).

Asks the wiki's MediaWiki API for each image's URL, downloads it, crops a square biased toward
the face (a symbol: trimmed to its marks, transparency kept), writes a webp under
web/public/art/ and regenerates docs/creditos-artes.md.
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
SYMBOL_PX = 256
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
    # Threats above VD 160 (docs/adr/0007).
    "annihilation": ("Aniquilação", "Aniquilação no Livro de Regras.png"),
    "needy_one": ("O Carente", "Arte do Carente em Calamidade.jpg"),
    "enpap_x": ("Enpap-X", "Arte do Enpap em Desconjuração.jpg"),
    "kerberos": ("Kerberos", "Arte do Kerberos em Livro de Regras.png"),
    "minotaur": ("Minotauro", "Miniatura Minotauro em Calamidade.png"),
    "blood_titan": ("Titã de Sangue", "Variação Zumbi de Sangue Colossal no Livro de Regras.png"),
    "the_devil": ("O Diabo", "Arte do Diabo no Livro de Regras.png"),
    "black_death_ghoul": (
        "Carniçal Preto da Morte",
        "Arte do Carniçal Preto da Morte no livro de regras.png",
    ),
    "spiral_reaper": ("Ceifador Espiral", "Arte de Ceifador Espiral em Livro de Regras.png"),
    "marionette": ("A Marionete", "Miniatura da Marionete em Calamidade.png"),
    "conjoined_mummy": ("Múmias", "Miniatura Múmia Xifópaga em Calamidade.png"),
    "nidere": ("Nidere", "Nidere no Livro de Regras.png"),
    "sempiternal": ("Sempiternal", "Arte do Sempiternal no livro de regras.png"),
    "god_of_death": ("O Deus da Morte", "Arte do Deus da Morte no livro de regras.png"),
    "angel": ("Anjo", "Arte de Anjo em Livro de Regras.png"),
    "bogeyman": ("Bicho-Papão", "Arte do Bicho-Papão em Livro de Regras.jpg"),
    "lurker": ("O Espreitador", "Arte do Espreitador no Livro de Regras.png"),
    "stranger": ("Estrangeiro", "Arte do Estrangeiro em Livro de Regras.png"),
    "idle_one": ("Ocioso", "Arte de Ocioso em Livro de Regras.png"),
    "shadow_crawler": ("Rastejador Sombrio", "Arte de Rastejador Sombrio em Livro de Regras.png"),
    "silhouette": ("Silhueta", "Arte de Silhueta em Livro de Regras.png"),
    "mask_of_despair": ("Relíquia de Conhecimento", "Máscara do Desespero.png"),
    "anomaly": ("Anomalia", "Arte da Anomalia no Livro de Regras.jpg"),
    "anomiatic": ("Anomiático", "Arte do Anormiático no livro de regras.png"),
    "infecticide": ("Infecticídio", "Arte de Infecticidio em Livro de Regras.png"),
    "telopsia": ("Telopsia", "Telopsia.png"),
    "tempestuous": ("Tempestuoso", "Arte de Tempestuoso em Livro de Regras.png"),
    "traveler": ("Viajante", "Miniatura Viajante em Desconjuração.png"),
    "host": ("O Anfitrião", "O Anfitrião no Livro de Regras.png"),
    "beheaded_woman": ("Degolificada", "Degolificada na Arte do Livro de Regras.png"),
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
    "alexsander_kothe": ("Alexsander Kothe", "Alexsander Kothe em Desconjuração.png"),
    "daniel_hartmann": ("Daniel Hartmann", "Daniel Hartmann em Desconjuração.png"),
    "cristopher_cohen": ("Cristopher Cohen", "Cristopher Cohen em Desconjuração.png"),
    "erin_parker": ("Erin Parker", "Arte Promocional Erin Parker em Desconjuração.jpg"),
    "luciano_carvalho": ("Luciano Carvalho", "Luciano Carvalho Desconjuração.png"),
    "artemis_rodrigues": ("Artemis Deordelin Rodrigues", "Banner de Artemis em Calamidade.jpg"),
    "theodore_bagwell": ("Theodore Bagwell", "Banner de T-Bag em Calamidade.jpg"),
    "boris_lukic": ("Boris Lukic", "Banner de Boris em Calamidade.jpg"),
    "damir_lukic": ("Damir Lukic", "Banner de Damir em Calamidade.jpg"),
    "alexandre": ("Alexandre", "Arte Alexandre em Sinais Do Outro Lado.png"),
    "dara_venturini": ("Dara Alice Venturini", "Arte Dara em Sinais do Outro Lado.png"),
    "guilherme_santos": ("Guilherme Santos", "Arte Guizo em Sinais do Outro Lado.png"),
    "lirio_tellini": ("Lírio Tellini", "Arte Lírio em Sinais Do Outro Lado.png"),
    "francisco_albuquerque": ("Francisco Albuquerque", "Arte Chico em Sinais Do Outro Lado.png"),
}

# element id -> (wiki page, image file): the five symbols of the Other Side, white on
# transparent, used as the interface's element icons.
ELEMENT_ART: Mapping[str, tuple[str, str]] = {
    "blood": ("Sangue", "Sangue.png"),
    "death": ("Morte", "Morte.png"),
    "knowledge": ("Conhecimento", "Conhecimento.png"),
    "energy": ("Energia", "Energia.png"),
    "fear": ("Medo", "Medo.png"),
}

CREDITS_HEADER = """\
# Créditos das artes

Retratos e símbolos da [wiki oficial de Ordem Paranormal](https://ordemparanormal.fandom.com),
usados com permissão neste projeto escolar (ADR 0006). Arquivo gerado por
`scripts/fetch_wiki_art.py`; não edite à mão.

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


def square_symbol(original: bytes) -> Image.Image:
    """A SYMBOL_PX transparent square with the symbol's marks centered, nothing cropped off."""
    image = Image.open(io.BytesIO(original)).convert("RGBA")
    image = image.crop(image.getbbox())
    side = max(image.size)
    square = Image.new("RGBA", (side, side))
    square.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
    return square.resize((SYMBOL_PX, SYMBOL_PX), Image.Resampling.LANCZOS)


def fetch_portrait(file_name: str, out: Path, force: bool) -> str:
    """Write the art of ``file_name`` to ``out`` unless it is there; its source URL."""
    url = image_url(file_name)
    if out.exists() and not force:
        return url
    out.parent.mkdir(parents=True, exist_ok=True)
    shape = square_symbol if out.parent.name == "elements" else square_portrait
    shape(http_get(url)).save(out, "WEBP", quality=WEBP_QUALITY, method=6)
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
        "Símbolos dos elementos": fetch_group("elements", ELEMENT_ART, force),
    }
    body = "".join(
        f"## {title}\n\n" + "\n".join(lines) + "\n\n" for title, lines in sections.items()
    )
    CREDITS.write_text(CREDITS_HEADER + body.rstrip() + "\n", encoding="utf-8")
    total = sum(len(lines) for lines in sections.values())
    expected = len(THREAT_ART) + len(AGENT_ART) + len(ELEMENT_ART)
    print(f"{total} de {expected} artes em {ART_DIR}; {CREDITS}")


if __name__ == "__main__":
    main()
