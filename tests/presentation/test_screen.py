import re

from ordem_tpk.presentation.cards import Card
from ordem_tpk.presentation.screen import (
    PAGE_CSS,
    big_figure,
    bullet_list,
    card,
    notice,
    row,
    stage_title,
    strip,
    table,
    text_block,
    top_bar,
)


def test_every_text_is_escaped() -> None:
    hostile = "<script>x</script>"
    blocks = [
        top_bar(hostile, hostile),
        stage_title(hostile),
        text_block(hostile),
        big_figure(hostile, hostile),
        card(Card(hostile, (hostile,))),
        strip([hostile]),
        notice(hostile),
        bullet_list([hostile]),
        table([hostile], [[hostile]]),
    ]
    assert not [block for block in blocks if "<script>" in block]


def test_main_numbers_and_body_meet_projector_sizes() -> None:
    sizes = {
        name: int(px)
        for name, px in re.findall(r"\.(op-[a-z-]+) \{[^}]*?font-size: (\d+)px", PAGE_CSS)
    }
    assert sizes["op-big"] >= 48
    assert min(sizes.values()) >= 24


def test_figure_carries_its_color() -> None:
    assert 'style="color: #ff5c5c"' in big_figure("MORTAL", "Veredito", "#ff5c5c")


def test_layout_helpers_wrap_their_content() -> None:
    assert row(["<i>a</i>", "<i>b</i>"]) == '<div class="op-row"><i>a</i><i>b</i></div>'
    assert text_block("x") == '<div class="op-text">x</div>'
    assert strip([]) == ""
