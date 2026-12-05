"""A Ranged Aid or Healing reaches; the template's RANGE word does not say so.

Aid (6E1 p.169) and Healing (6E1 p.234) are No Range powers. The Ranged (+1/2)
Advantage (6E1 p.344) gives a No Range power Standard Range, ten metres per
Base Point (6E1 p.131-132).

Two readings answer two questions, the same as in HD:

* ``range`` is the template's word, whether the power is ranged BY DEFAULT
  (HD ``GenericObject.getRange``). It stays "No" on a Ranged Aid, and must:
  it is what HD reports.
* ``range_value`` is the reach with the power's modifiers applied (HD
  ``getRangeValue``): metres, -1 for Line Of Sight, 0 for none.
* ``is_ranged`` asks the question a consumer means by "does it reach past
  touch": ``range_value != 0``, HD's own test (``Ranged.included``,
  Ranged.java:127; HTMLWriter.java:4269).

Found 2026-12-05 by kirby-combat's review: its adjustment offers gated on
``range == "Yes"`` and so treated a Ranged Aid as touch-only.

The powers are hand-built here (no corpus character). The pinned numbers are
the Java HD oracle's own echo (``hd6cli.sh --included`` on this same document,
2026-12-05): Ranged Aid 2d6 = 120, Ranged Healing 2d6 = 200, plain Aid = 0.
"""
from __future__ import annotations

import pytest

from kirby_cost.io.formats import load_build


@pytest.fixture(scope="module")
def powers(tmp_path_factory):
    from tests import kitchen_sink as ks

    doc = ks.build()
    ks._ID = 20261205000000
    ranged = lambda: ks.modifier("RANGED", "Ranged", "0.5", option="RANGED",  # noqa: E731
                                 option_alias="Ranged")
    extra = "\n".join([
        ks.power("AID", "Aid", 2, 40, name="Ranged Aid", input_="STR", children=[ranged()]),
        ks.power("HEALING", "Healing", 2, 41, name="Ranged Healing", input_="BODY",
                 children=[ranged()]),
        ks.power("AID", "Aid", 2, 42, name="Touch Aid", input_="STR"),
        ks.power("ENERGYBLAST", "Blast", 4, 43, name="Sight Blast", children=[
            ks.modifier("LOS", "Line Of Sight", "0.5")]),
    ])
    cut = doc.index("</POWERS>")
    path = tmp_path_factory.mktemp("ranged") / "RangedAdjustment.hdc"
    path.write_text(doc[:cut] + extra + "\n" + doc[cut:], encoding="utf-16")
    hero = load_build(str(path), format="hdc")
    return {p.name: p for p in hero.powers}


@pytest.mark.parametrize("name, metres", [("Ranged Aid", 120), ("Ranged Healing", 200)])
def test_a_ranged_adjustment_power_reaches_ten_metres_per_base_point(powers, name, metres):
    power = powers[name]
    assert power.range == "No"          # the template's word; HD reports the same
    assert power.range_value == metres  # HD's echo
    assert power.is_ranged is True


def test_a_plain_aid_is_touch_only(powers):
    aid = powers["Touch Aid"]
    assert (aid.range, aid.range_value, aid.is_ranged) == ("No", 0, False)


def test_a_line_of_sight_power_is_ranged(powers):
    """-1 is Line Of Sight (HD ``getRangeValue``), and LOS reaches."""
    blast = powers["Sight Blast"]
    assert (blast.range_value, blast.is_ranged) == (-1, True)
