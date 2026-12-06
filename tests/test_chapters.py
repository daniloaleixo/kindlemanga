import pytest

from kindlemanga.chapters import ChapterInfo, SpecError, parse_spec, select


def build():
    names = []
    for i in range(1, 148):
        names.append(f"Chapter {i}")
        if i == 51:
            names.append("Chapter 51.5")
        if i == 60:
            names.append("Chapter 60")
    names.append("Oneshot")
    out = []
    for pos, name in enumerate(names):
        num = float(name.split()[1]) if name.startswith("Chapter") else None
        out.append(ChapterInfo(position=pos, name=name, number=num))
    return out


CH = build()


def names(sel):
    return [c.name for c in sel.chapters]


@pytest.mark.parametrize("spec", ["51-147", "51-", "12", "all", "1,3,5-7"])
def test_parse_accepts(spec):
    assert parse_spec(spec) is not None


@pytest.mark.parametrize("spec", ["", "5-3", "a", "1,,2"])
def test_parse_rejects(spec):
    with pytest.raises(SpecError):
        parse_spec(spec)


def test_parse_values():
    assert parse_spec("all") == "all"
    assert parse_spec("51-") == [(51.0, float("inf"))]
    assert parse_spec("1,3,5-7") == [(1.0, 1.0), (3.0, 3.0), (5.0, 7.0)]


def test_select_range_with_duplicate_and_half():
    sel = select(CH, "51-60")
    assert names(sel)[:3] == ["Chapter 51", "Chapter 51.5", "Chapter 52"]
    assert names(sel)[-1] == "Chapter 60"
    assert len(sel.chapters) == 11
    first60 = next(c for c in CH if c.name == "Chapter 60")
    assert sel.chapters[-1].position == first60.position
    assert any("Chapter 60 is listed twice; using the first" in w for w in sel.warnings)


def test_select_past_end():
    sel = select(CH, "140-200")
    assert names(sel) == [f"Chapter {i}" for i in range(140, 148)]
    assert sel.warnings == ["Chapters 148–200 not found"]


def test_select_all():
    sel = select(CH, "all")
    assert len(sel.chapters) == len(CH)
    assert "Oneshot" in names(sel)


def test_select_open_ended():
    sel = select(CH, "51-")
    assert names(sel)[-1] == "Chapter 147"
    assert "Oneshot" not in names(sel)
    assert not any("not found" in w for w in sel.warnings)


def test_select_missing_single():
    sel = select(CH, "999")
    assert sel.chapters == []
    assert sel.warnings == ["Chapter 999 not found"]
