"""Adding Damage Classes to an attack whose Advantages change how it hurts
(6E2 100-101): one step down the Advantage's column for each."""
from __future__ import annotations

import pytest

from kirby_cost.engine.damage import Dice, shift_damage_classes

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
