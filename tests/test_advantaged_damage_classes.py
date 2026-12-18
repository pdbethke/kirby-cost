"""Adding Damage Classes to an attack whose Advantages change how it hurts
(6E2 100-101): one step down the Advantage's column for each."""
from __future__ import annotations

import pytest

from kirby_cost.engine.damage import (
    Dice, add_strength, augment_with_str, damage_class_row, hand_to_hand_dice,
    shift_damage_classes,
)

_PIP = {"": (False, False), "+1": (True, False), "-1": (False, True)}


def _d(text):
    """"2½d6-1" as Dice; "1 point" is a bare pip."""
    if text == "1 point":
        return Dice(0, False, True, False)
    whole, pip = text.split("d6")
    plus, minus = _PIP[pip]
    return Dice(int(whole.replace("½", "") or 0), "½" in whole, plus, minus)


def _shift(text, kind, dcs, advantage, row=None):
    return shift_damage_classes(_d(text), kind, dcs, advantage=advantage, row=row)[0]


@pytest.mark.parametrize("start, kind, dcs, advantage, end", [
    ("½d6", "killing", 12, 0.25, "3½d6"),    # Matterhorn's dagger, STR 60 (6E2 99)
    ("1½d6", "killing", 1, 0, "2d6"),        # Chan Hseng's sword (6E2 100)
    ("2d6", "killing", 2, 0, "2½d6"),
    ("1d6", "killing", 3, 0.25, "2d6-1"),
    ("1d6", "killing", 3, 0.5, "1½d6"),
    ("1d6", "killing", 3, 0.75, "1d6+1"),
    ("1d6", "killing", 3, 1, "1d6+1"),
    ("2d6", "killing", 3, 0.5, "2½d6"),
    ("4d6", "normal", 3, 0.25, "6d6"),
    ("4d6", "normal", 3, 0.5, "6d6"),
    ("4½d6", "normal", 3, 0, "7½d6"),        # its half die stays beside them
    ("4d6", "normal", 3, 1, "5½d6"),
])
def test_one_step_down_the_column_for_each_damage_class(start, kind, dcs, advantage, end):
    assert _shift(start, kind, dcs, advantage) == _d(end)


@pytest.mark.parametrize("kind, advantage, start, end", [
    ("killing", 0.25, "5d6", "5d6+1"), ("killing", 0.5, "4d6+1", "4½d6"),
    ("killing", 0.75, "4d6-1", "4d6"), ("killing", 1, "3d6+1", "3d6+1"),
    ("normal", 0.25, "16d6", "17d6"), ("normal", 0.5, "13d6", "14d6"),
])
def test_past_the_printed_rows_a_column_goes_on_as_it_was_going(kind, advantage, start, end):
    """The table stops at 20 DCs; each column repeats, some DCs to some dice."""
    assert _shift(start, kind, 1, advantage, row=20) == _d(end)


def test_past_the_printed_columns_the_dice_are_priced():
    """6E2 97: Active Points for 1d6, Advantages in, over 5. A Killing die at
    +2 is 45 points, 9 DCs: three buy a third of one."""
    assert _shift("1d6", "killing", 3, 2) == _d("1d6+1")
    assert _shift("4d6", "normal", 3, 2) == _d("5d6")


@pytest.mark.parametrize("kind", ["killing", "normal"])
@pytest.mark.parametrize("advantage", [0.25, 0.5, 0.75, 1, 1.25, 2.5])
def test_more_damage_classes_never_do_less(kind, advantage):
    rank = lambda d: 6 * d.full + 4 * d.half + 2 * d.plus_one - 2 * d.minus_one
    climb = [rank(_shift("2d6", kind, n, advantage)) for n in range(60)]
    assert climb == sorted(climb) and climb[0] == 12


def test_two_additions_are_worth_their_sum():
    """Two rows can hold the same dice (1d6+1 is 8 and 9 DC at +1), so the
    second addition goes on from the row, not from the dice."""
    for first in range(1, 8):
        dice, row = shift_damage_classes(_d("1d6"), "killing", first, advantage=1, row=None)
        twice, _ = shift_damage_classes(dice, "killing", 3, advantage=1, row=row)
        assert twice == _shift("1d6", "killing", first + 3, 1)


def test_a_row_that_does_not_hold_the_dice_is_not_read():
    """A Drain since then has moved them."""
    assert _shift("2d6", "killing", 3, 0.5, row=4) == _d("2½d6")


# -- Taking Damage Classes off (6E1 183-184, 388; 6E2 49) --------------------

@pytest.mark.parametrize("start, kind, dcs, advantage, end", [
    ("10d6", "normal", -6, 1, "7d6"),        # the book's Area Blast (6E1 184)
    ("10d6", "normal", -4, 1, "8d6"),
    ("3d6+1", "killing", -6, 0, "1d6+1"),    # Andarra's belt (6E1 183)
    ("12d6", "normal", -4, 0, "8d6"),        # the troll's hammer (6E1 388)
    ("2d6", "killing", -2, 0.25, "1½d6"),
    ("1d6", "killing", -9, 0.5, "0d6"),
    ("6½d6", "normal", -2, 0, "4½d6"),       # a half die is not a DC (6E2 99)
])
def test_one_step_up_the_column_for_each_damage_class_lost(start, kind, dcs, advantage, end):
    assert _shift(start, kind, dcs, advantage) == _d(end)


@pytest.mark.parametrize("kind", ["killing", "normal"])
@pytest.mark.parametrize("advantage", [0, 0.25, 0.5, 0.75, 1, 1.25, 2.5])
def test_fewer_damage_classes_never_do_more(kind, advantage):
    rank = lambda d: 6 * d.full + 4 * d.half + 2 * d.plus_one - 2 * d.minus_one
    fall = [rank(_shift("4d6", kind, -n, advantage)) for n in range(40)]
    assert fall == sorted(fall, reverse=True) and fall[0] == 24 and fall[-1] == 0


# -- STR (6E1 231, 242; 6E2 99-100) ------------------------------------------

def _str(text, kind, strength, advantage):
    return add_strength(_d(text), kind, strength, advantage=advantage)[0]


@pytest.mark.parametrize("start, strength, advantage, end", [
    ("½d6", 60, 0.25, "1d6+1"),   # Matterhorn's dagger, doubled and no more (6E2 99)
    ("1d6", 10, 0.25, "1½d6"),
    ("1d6", 10, 0.5, "1d6+1"),
    ("1d6", 4, 0.5, "1d6"),       # a full 5 STR or nothing (6E2 99)
    ("1d6", 15, 0, "2d6"),
    ("1d6", 60, 1, "2d6"),
])
def test_str_goes_down_the_weapons_own_column(start, strength, advantage, end):
    assert _str(start, "killing", strength, advantage) == _d(end)


def test_without_advantages_str_adds_as_it_did():
    for full in range(6):
        for kind in ("killing", "normal"):
            for strength in range(0, 61):
                dice = Dice(full, False, False, False)
                assert (add_strength(dice, kind, strength, advantage=0)[0]
                        == augment_with_str(dice, kind, strength))


@pytest.mark.parametrize("attack, strength, advantage, end", [
    ("4d6", 50, 0, "14d6"),       # on top of his own damage, all of it (6E1 231)
    ("2d6", 13, 0, "4½d6"),       # STR 13 is 2½d6
    ("2½d6", 13, 0, "5d6"),
    ("4d6", 20, 0.25, "7d6"),     # 5 DC, and four rows
    ("4d6", 2, 0, "0d6"),         # no HA without ½d6 of STR (6E1 231)
])
def test_a_hand_to_hand_attack_adds_to_his_str_damage(attack, strength, advantage, end):
    assert hand_to_hand_dice(_d(attack), strength, advantage=advantage)[0] == _d(end)


# -- Which column a purchase is in (6E2 97-98) -------------------------------

@pytest.mark.parametrize("xmlid, picks, column", [
    ("ENERGYBLAST", (), 0), ("ENERGYBLAST", (("ARMORPIERCING", 1),), 0.25),
    ("ENERGYBLAST", (("REDUCEDEND", 0, "ZERO"),), 0),
    ("RKA", (("PENETRATING", 1),), 0.5),
    ("EGOATTACK", (), 1),                        # 10 points a die: 2 DCs (6E2 97)
    ("EGOATTACK", (("ARMORPIERCING", 1),), 1.5),   # 12½ points a die
])
def test_the_column_is_what_1d6_costs(xmlid, picks, column):
    from kirby_cost.builder import Kind, Pick, Purchase, Template, apply, buy, new_build
    from kirby_cost.engine.damage import BOOK_DAMAGE_ADVANTAGES, damage_class_column
    from kirby_cost.io.build_json import build_from_json

    provider = _provider()
    template = provider.for_template(Template.SUPERHEROIC.value)
    doc = new_build(Template.SUPERHEROIC, template_provider=provider, name="x",
                    base_points=400, disad_points=0, experience=0)
    said = {"EGOATTACK": "Human", "ENERGYBLAST": "ED", "RKA": "PD"}[xmlid]
    picks = tuple(Pick(p[0], p[1], p[2] if len(p) > 2 else None) for p in picks)
    doc = apply(doc, [buy(doc, Purchase(Kind.POWER, xmlid, 4, "It", None, (), picks, said),
                          template=template)])
    (power,) = build_from_json(doc).powers
    assert damage_class_column(power, BOOK_DAMAGE_ADVANTAGES) == column


def _provider():
    from kirby_cost.template.hdt_provider import HDTTemplateProvider

    return HDTTemplateProvider()


@pytest.mark.parametrize("dice, kind, advantage, row", [
    ("1d6+1", "killing", 0, 4), ("2d6", "killing", 0.25, 8),
    ("1d6", "killing", 0.5, 4),      # rows 4 and 5 both hold it: the first
    ("5d6", "normal", 0, 5), ("0d6", "killing", 0.25, 0),
])
def test_the_row_dice_stand_at(dice, kind, advantage, row):
    assert damage_class_row(_d(dice), kind, advantage=advantage) == row


# -- No more than double the base attack (6E2 99-100) ------------------------

def test_the_three_rulings_a_gm_can_make_on_doubling():
    from kirby_cost.engine.damage import Doubling

    assert {d.value for d in Doubling} == {"nothing", "strength", "everything"}


@pytest.mark.parametrize("kind, dice, base, left", [
    # The book's dagger: 1/2d6 Killing is 2 DCs, so 4 DCs, 1d6+1 (6E2 99).
    ("killing", "2d6", "½d6", "1d6+1"),
    ("killing", "1d6+1", "½d6", "1d6+1"),
    ("killing", "1d6", "½d6", "1d6"),
    # Brak's: 1d6-1 Killing is 2 DCs too (6E2 100).
    ("killing", "2½d6", "1d6-1", "1d6+1"),
    # A Normal half die doubles to a whole one.
    ("normal", "9d6", "3½d6", "7d6"),
    ("normal", "6d6", "3½d6", "6d6"),
    ("normal", "13d6", "4d6", "8d6"),
])
def test_dice_are_cut_to_double_the_base_attack(kind, dice, base, left):
    from kirby_cost.engine.damage import at_most_double

    assert at_most_double(_d(dice), _d(base), kind) == _d(left)
