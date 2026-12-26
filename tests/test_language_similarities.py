"""What a language costs under a file's own Language Similarities rules (Language.java:432-645).

The chart here is invented: the real one is Hero Games' and comes from the reader's own template.
"""
from __future__ import annotations

import pytest

from kirby_cost.io.build_json import build_from_json, to_build_json
from kirby_cost.objects.skills import language as language_module
from kirby_cost.objects.skills.language import ChartEntry

#: How well it is spoken, and what the file states that costs.
BASIC, FLUENT, ACCENT = ("BASIC", 1.0), ("FLUENT", 2.0), ("ACCENT", 3.0)


@pytest.fixture(autouse=True)
def chart(monkeypatch):
    """Low and High are close (level 2); Far is like nothing."""
    low, high, far = (ChartEntry(n, f) for n, f in (("Low", "Hill"), ("High", "Hill"), ("Far", "Sea")))
    low.level2, high.level2 = ["HIGH"], ["LOW"]
    monkeypatch.setattr(language_module, "load_language_chart", lambda provider: [low, high, far])


def _costs(*spoken, **rules) -> list[float]:
    skills = [{"id": str(n), "xmlid": "LANGUAGES", "input": name, "option_id": how, "base_cost": cost,
               "native_tongue": native, "adders": adders}
              for n, (name, (how, cost), native, *adders) in enumerate(spoken, 1)]
    doc = {"name": "Test", "template": "builtIn.Superheroic6E.hdt", "base_points": 400,
           "disad_points": 75, "experience": 0, "characteristics": [], "powers": [], "skills": skills,
           "perks": [], "talents": [], "disadvantages": [], "language_similarities": True, **rules}
    hero = build_from_json(doc)
    costs = [s.real_cost for s in hero.skills]
    again = to_build_json(hero)
    assert {k: again[k] for k in rules} == rules
    assert [s.real_cost for s in build_from_json(again).skills] == costs
    return costs


def test_a_language_beside_one_like_it_never_costs_less_than_a_point():
    assert _costs(("Low", BASIC, False), ("High", BASIC, False)) == [1, 1]


def test_only_a_language_already_known_makes_another_cheaper():
    """The one listed above, however little of it he speaks; never the one below."""
    assert _costs(("Far", ACCENT, False), ("Low", ACCENT, False), ("High", ACCENT, False)) == [3, 3, 2]
    assert _costs(("Low", BASIC, False), ("High", ACCENT, False)) == [1, 2]


def test_a_language_like_no_other_costs_a_point_more_where_the_file_says_so():
    spoken = ("Low", FLUENT, True), ("High", FLUENT, False), ("Far", FLUENT, False)
    assert _costs(*spoken) == [0, 1, 2]
    assert _costs(*spoken, penalize_no_level1=True) == [0, 1, 3]


def test_reading_costs_nothing_where_the_file_says_so():
    reads = {"xmlid": "LITERACY", "base_cost": 1.0, "selected": True}
    spoken = ("Low", FLUENT, True, reads), ("Far", FLUENT, False, reads)
    assert _costs(*spoken) == [0, 3]
    assert _costs(*spoken, literacy_free=True) == [0, 2]
