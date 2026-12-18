"""Damage-class arithmetic.

**Anything that derives cost or dice belongs to this engine.** A consumer acts
on the numbers it is given; it does not work them out again. This module holds
the dice derivations a combat layer needs and used to compute for itself.

The one that prompted it: kirby-combat carried its own `STR // 5`, which drops
the half-die a remainder above 2 buys. The two answers disagreed on 22 of 56
STR values, and 9 of 107 corpus villains were rolled short -- STR 13 is
2 1/2d6 by the engine and was 2d6 in combat. Both answers looked plausible,
which is what made it dangerous.
"""
from __future__ import annotations

from enum import Enum
from typing import NamedTuple

NORMAL = "normal"
KILLING = "killing"


def str_damage_classes(strength: int) -> int:
    """Damage Classes a given STR contributes: one per 5 points (6E1 p43)."""
    return max(strength, 0) // 5


def strike_dice(strength: int) -> tuple[int, bool]:
    """A bare Strike's dice for a given STR, as (full d6, half d6).

    The same arithmetic `Strength.damage_dice` reports for a loaded
    characteristic, reachable from a plain number for callers that hold the
    STR value rather than the object.
    """
    strength = max(strength, 0)
    return strength // 5, (strength % 5) >= 3


class Dice(NamedTuple):
    """An attack's damage dice: whole dice, a half die, and HD's pip adders.

    ``minus_one`` is HD's MINUSONEPIP, whose alias is "+1d6 -1": ``full``
    already counts the die it adds, and the pip comes off. Every field is
    required -- a missing adder is a decision, not a default.
    """

    full: int
    half: bool
    plus_one: bool
    minus_one: bool


def _require_type(damage_type: str) -> None:
    if damage_type not in (NORMAL, KILLING):
        raise ValueError(
            f"no Damage Class Table column for damage type {damage_type!r}; "
            f"this table covers {NORMAL!r} and {KILLING!r} (6E2 p.97)"
        )


def damage_classes(dice: Dice, damage_type: str) -> int:
    """How many Damage Classes these dice are (6E2 p.97).

    Normal Damage: one per whole die. A half die is not a Damage Class
    (6E2 p.99: "there's no such thing as a 'half Damage Class'"), and a
    "+1d6 -1" counts as the die below it.

    Killing Damage: 5 Active Points a DC, so 3 a die, 2 for a half die, 1
    for a +1 pip, and -1 for HD's "+1d6 -1" rung (the Peacemaker's 2d6-1 is
    5 DC, the half-die's price).
    """
    _require_type(damage_type)
    if damage_type == NORMAL:
        return dice.full - (1 if dice.minus_one else 0)
    return (dice.full * 3 + (2 if dice.half else 0)
            + (1 if dice.plus_one else 0) - (1 if dice.minus_one else 0))


def dice_for(dcs: int, damage_type: str) -> Dice:
    """The dice a number of Damage Classes buys (6E2 p.97's table).

    Killing: 1 DC is +1, 2 DC is 1/2d6, 3 DC is 1d6, and so on up.
    """
    _require_type(damage_type)
    if dcs < 0:
        raise ValueError(f"a Damage Class count can't be negative: {dcs}")
    if damage_type == NORMAL:
        return Dice(full=dcs, half=False, plus_one=False, minus_one=False)
    full, rem = divmod(dcs, 3)
    return Dice(full=full, half=rem == 2, plus_one=rem == 1, minus_one=False)


def add_damage_classes(dice: Dice, damage_type: str, added: int) -> Dice:
    """These dice with ``added`` whole Damage Classes on top (6E2 p.99).

    "+1 DC for each +1 DC ... regardless of the type of damage done": a
    Martial Strike's +2 DC takes a 3d6 club to 5d6 and a 1d6 HKA sword to
    1 1/2d6. A Normal attack keeps its half die (a half die is not a DC, so
    adding DCs adds whole dice beside it); a Killing attack is re-read off
    the table at its new total.
    """
    _require_type(damage_type)
    if added < 0:
        raise ValueError(f"can't add a negative number of Damage Classes: {added}")
    if added == 0:
        return dice
    if damage_type == NORMAL:
        return dice._replace(full=dice.full + added)
    return dice_for(damage_classes(dice, KILLING) + added, KILLING)


def augment_with_str(dice: Dice, damage_type: str, strength: int) -> Dice:
    """An attack's dice after adding STR (6E1 p.43, 6E2 p.99).

      * Each full 5 STR adds 1 Damage Class (6E2 p.99: "a full 5 extra
        points of STR ... to get +1 DC").
      * The Doubling Rule: no more DCs from STR than the attack's own DCs.
        A 1d6 (3 DC) HKA takes at most 3 DC of STR, reaching 2d6.

    Killing Damage is counted in DCs, not half-die steps: STR 5 on a 1d6
    HKA is 1d6+1. Counting steps (which this did until 0.8.0) gave
    1 1/2d6, and dropped a +1 pip entirely.
    """
    _require_type(damage_type)
    if strength <= 0:
        return dice
    base = damage_classes(dice, damage_type)
    return add_damage_classes(dice, damage_type, min(str_damage_classes(strength), base))


# -- Adding to an attack with Advantages (6E2 100-101) -----------------------

#: The Quick-Reference Tables' Advantaged columns (6E2 101), DC 1 to 20. "1"
#: is the one point a Killing Attack starts at; "-" buys nothing yet.
_COLUMNS = {
    (NORMAL, 0.25): "½ 1 2 3 4 5 5½ 6 7 8 9 9½ 10 11 12 13 13½ 14 15 16",
    (NORMAL, 0.5): "½ 1 2 2½ 3 4 4½ 5 6 6½ 7 8 8½ 9 10 10½ 11 12 12½ 13",
    (NORMAL, 0.75): "½ 1 1½ 2 3 3½ 4 4½ 5 5½ 6 7 7½ 8 8½ 9 9½ 10 11 11½",
    (NORMAL, 1.0): "½ 1 1½ 2 2½ 3 3½ 4 4½ 5 5½ 6 6½ 7 7½ 8 8½ 9 9½ 10",
    (KILLING, 0.25): "+1 ½ 1-1 1 1+1 1½ 2-1 2 2+1 2½ 3-1 3 3+1 3½ 4-1 4 4+1 4½ 5-1 5",
    (KILLING, 0.5): "- +1 ½ 1 1 1+1 1½ 2-1 2 2+1 2+1 2½ 3 3 3+1 3½ 4-1 4 4+1 4+1",
    (KILLING, 0.75): "- +1 ½ 1-1 1 1 1+1 1+1 1½ 2-1 2 2+1 2+1 2½ 3-1 3 3+1 3+1 3½ 4-1",
    (KILLING, 1.0): "- +1 +1 ½ 1-1 1 1 1+1 1+1 1½ 2-1 2 2 2+1 2+1 2½ 3-1 3 3 3+1",
}

#: Past DC 20 a column goes on as it was going: so many DCs to so many dice.
_PERIOD = {
    (NORMAL, 0.25): (5, 4), (NORMAL, 0.5): (3, 2), (NORMAL, 0.75): (7, 4), (NORMAL, 1.0): (2, 1),
    (KILLING, 0.25): (4, 1), (KILLING, 0.5): (9, 2), (KILLING, 0.75): (5, 1), (KILLING, 1.0): (6, 1),
}

_NOTHING = Dice(full=0, half=False, plus_one=False, minus_one=False)


def _read(cell: str) -> Dice:
    if cell == "-":
        return _NOTHING
    whole, plus, _ = cell.partition("+")
    whole, minus, _ = whole.partition("-")
    return Dice(full=int(whole.rstrip("½") or 0), half=whole.endswith("½"),
                plus_one=bool(plus), minus_one=bool(minus))


def _row_dice(row: int, damage_type: str, advantage: float) -> Dice:
    """What ``row`` Damage Classes are in that Advantage's column."""
    if row <= 0:
        return _NOTHING
    key = (damage_type, advantage)
    if key in _COLUMNS:
        cells = _COLUMNS[key].split()
        if row <= len(cells):
            return _read(cells[row - 1])
        every, more = _PERIOD[key]
        turns = -(-(row - len(cells)) // every)
        dice = _read(cells[row - turns * every - 1])
        return dice._replace(full=dice.full + turns * more)
    # No printed column: price 1d6 (6E2 97). A Normal die is sold by halves
    # and a Killing die by thirds, whole steps only.
    if damage_type == NORMAL:
        halves = int(2 * row / (1 + advantage) + 1e-9)
        return Dice(full=halves // 2, half=bool(halves % 2), plus_one=False, minus_one=False)
    return dice_for(int(row / (1 + advantage) + 1e-9), KILLING)


def _rank(dice: Dice, damage_type: str) -> int:
    """Which of two dice is more; ½d6 and 1d6-1 Killing are the same price."""
    if damage_type == KILLING:
        return damage_classes(dice, KILLING)
    return 2 * dice.full + dice.half - 2 * dice.minus_one


def _row_of(dice: Dice, damage_type: str, advantage: float) -> int:
    """The first row holding these dice, or the most the column has below them."""
    want, best, best_rank, row = _rank(dice, damage_type), 0, 0, 1
    while (rank := _rank(_row_dice(row, damage_type, advantage), damage_type)) <= want:
        if rank > best_rank:
            best, best_rank = row, rank
        row += 1
    return best


def damage_class_row(dice: Dice, damage_type: str, *, advantage: float) -> int:
    """How many Damage Classes these dice are, at what one is worth to the
    attack's Advantages: their row in that column of 6E2 101, the first that
    holds them, or the last the column has below them."""
    _require_type(damage_type)
    return (_row_of(dice, damage_type, advantage) if advantage
            else damage_classes(dice, damage_type))


def shift_damage_classes(dice: Dice, damage_type: str, dcs: int, *, advantage: float,
                         row: int | None) -> tuple[Dice, int | None]:
    """``dice`` with ``dcs`` Damage Classes added, or taken off when negative
    (Damage Negation, 6E1 183-184), for an attack whose Advantages that change
    how the victim takes damage total ``advantage`` (`damage_advantage`): find
    the dice in that column of 6E2 101 and go a row for each DC (6E2 100).
    With none, 1 DC is 1 DC (`add_damage_classes`), and taking them off a
    Normal attack leaves its half die, which is not a DC (6E2 99), until its
    whole dice are gone.

    Returns the dice and the row they came to, to hand back as ``row`` when
    more is added: two rows can hold the same dice, and two additions are
    worth their sum. None finds the row from the dice, as does a row that no
    longer holds them (a Drain since).
    """
    _require_type(damage_type)
    if not dcs:
        return dice, row
    if not advantage:
        if dcs > 0:
            return add_damage_classes(dice, damage_type, dcs), row
        left = damage_classes(dice, damage_type) + dcs
        if damage_type == KILLING:
            return dice_for(max(0, left), KILLING), row
        return (dice._replace(full=dice.full + dcs) if dice.full + dcs >= 0 else _NOTHING), row
    if row is None or _row_dice(row, damage_type, advantage) != dice:
        row = _row_of(dice, damage_type, advantage)
    row = max(0, row + dcs)
    came_to = _row_dice(row, damage_type, advantage)
    # Dice the column does not hold are counted from the row below them.
    further = max if dcs > 0 else min
    return further(dice, came_to, key=lambda d: _rank(d, damage_type)), row


class Doubling(str, Enum):
    """What may no more than double an attack's base Damage Classes: the GM's
    ruling on the guideline of 6E2 99 ("unless he rules otherwise"). A weapon
    with a STR Minimum is doubled at most by STR whatever he rules (6E2 199)."""

    #: No limit.
    NOTHING = "nothing"
    #: His STR alone may no more than double it.
    STRENGTH = "strength"
    #: Everything he adds together may no more than double it: STR, Combat
    #: Skill Levels, a Haymaker, Martial Maneuvers, movement (6E2 99).
    EVERYTHING = "everything"


def at_most_double(dice: Dice, base: Dice, damage_type: str) -> Dice:
    """``dice``, or double the ``base`` attack when they are more than that
    (6E2 99-100). Double is counted in the base's own Damage Classes: the
    book's dagger, 1/2d6 Killing, is 2 DCs and stops at 4, 1d6+1."""
    _require_type(damage_type)
    if damage_type == KILLING:
        twice = dice_for(2 * damage_classes(base, KILLING), KILLING)
    else:
        full, half = divmod(2 * _rank(base, NORMAL), 2)
        twice = Dice(full=full, half=bool(half), plus_one=False, minus_one=False)
    return twice if _rank(dice, damage_type) > _rank(twice, damage_type) else dice


def add_strength(dice: Dice, damage_type: str, strength: int, *,
                 advantage: float) -> tuple[Dice, int | None]:
    """An attack's dice with STR added, and the row they came to: a Damage
    Class for each full 5 STR (6E1 242, 6E2 99-100), at what one is worth to
    its Advantages, and no more than double its own dice. The book's dagger,
    ½d6 Armor Piercing, stops at 1d6+1 whatever the STR (6E2 99)."""
    if not advantage:
        return augment_with_str(dice, damage_type, strength), None
    came_to, row = shift_damage_classes(
        dice, damage_type, str_damage_classes(strength), advantage=advantage, row=None)
    cut = at_most_double(came_to, dice, damage_type)
    return (cut, None) if cut != came_to else (came_to, row)


def hand_to_hand_dice(dice: Dice, strength: int, *,
                      advantage: float) -> tuple[Dice, int | None]:
    """A Hand-To-Hand Attack's dice on top of his STR damage (6E1 231: each
    die "adds to the character's regular damage from STR"), and the row they
    came to. Never cut to double the HA: it counts as STR damage itself (6E2
    99). He must use at least ½d6 of STR, or the HA does nothing (6E1 231).
    One with Advantages takes his STR as Damage Classes, down its column."""
    full, half = strike_dice(strength)
    if not full and not half:
        return _NOTHING, None
    if advantage:
        return shift_damage_classes(dice, NORMAL, str_damage_classes(strength),
                                    advantage=advantage, row=None)
    both = half and dice.half
    return dice._replace(full=dice.full + full + both, half=(half or dice.half) and not both), None


# -- Damage Classes of a purchase (6E2 96-98) --------------------------------

from dataclasses import dataclass as _dataclass


@_dataclass(frozen=True)
class DamageAdvantage:
    """An Advantage that counts toward an attack's Damage Classes: a
    modifier XMLID, narrowed (as the book narrows it) to one of its options
    or to the modifier carrying one adder. None means any."""

    xmlid: str
    option: str | None
    adder: str | None

    def __post_init__(self) -> None:
        for field in ("xmlid", "option", "adder"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, value.upper())

    def matches(self, modifier) -> bool:
        if (getattr(modifier, "xmlid", "") or "").upper() != self.xmlid:
            return False
        if self.option is not None:
            chosen = getattr(modifier, "selected_option", None)
            if (getattr(chosen, "xmlid", "") or "").upper() != self.option:
                return False
        if self.adder is not None:
            adders = getattr(modifier, "assigned_adders", None) or []
            if not any((getattr(a, "xmlid", "") or "").upper() == self.adder
                       for a in adders):
                return False
        return True


#: The Advantages 6E2 98 says TYPICALLY "directly affect how the victim
#: takes damage", and so count toward Damage Classes -- "though the final
#: decision is up to the GM". A campaign passes this, or its own trimmed or
#: extended list, to its DAMAGE_CLASSES limit; nothing applies it unasked.
#: Usable As Attack is Usable On Others' UAA option; Boostable Charges is
#: Charges with the Boostable adder. The book counts MegaScale only "in some
#: instances"; it is on this list because it is used often (Peter,
#: 2026-11-26), and a GM who rules it out for a campaign trims it.
BOOK_DAMAGE_ADVANTAGES: tuple[DamageAdvantage, ...] = tuple(
    DamageAdvantage(x, o, a) for x, o, a in (
        ("AOE", None, None), ("ARMORPIERCING", None, None),
        ("AVAD", None, None), ("AUTOFIRE", None, None),
        ("CHARGES", None, "BOOSTABLE"), ("CONTINUOUS", None, None),
        ("CUMULATIVE", None, None), ("DAMAGEOVERTIME", None, None),
        ("DOESBODY", None, None), ("DOESKB", None, None),
        ("DOUBLEKB", None, None), ("INCREASEDSTUNMULTIPLIER", None, None),
        ("MEGASCALE", None, None), ("PENETRATING", None, None),
        ("STICKY", None, None),
        ("TIMELIMIT", None, None), ("TRANSDIMENSIONAL", None, None),
        ("TRIGGER", None, None), ("UNCONTROLLED", None, None),
        ("UOO", "UAA", None), ("VARIABLEADVANTAGE", None, None),
        ("VARIABLESFX", None, None),
    ))


def damage_classes_of(power, counts: tuple[DamageAdvantage, ...]) -> float:
    """The Damage Classes of a purchase that does damage (6E2 96-97).

    One DC is 5 Active Points: a Blast is 1 DC a die, a Killing Attack 3, a
    Mental Blast (10 points a die) 2. Advantages count only when they
    directly affect how the victim takes damage -- the ``counts`` the GM
    names (`BOOK_DAMAGE_ADVANTAGES` is the book's typical list): Armor
    Piercing does, Reduced Endurance does not. So this is the purchase's
    Active Points with only those Advantages applied (the engine's own
    `_active_cost_where`, inheritance from a framework included), over 5.
    A purchase that does no damage (HD's ``DOESDAMAGE``) has none: asking
    raises rather than answering 0.
    """
    if not getattr(power, "does_damage", False):
        raise ValueError(f"{getattr(power, 'xmlid', power)!r} does no damage, "
                         "so has no Damage Classes")
    for cls in type(power).__mro__:
        if "_active_cost_where" in vars(cls):
            break
        if "_compute_active_cost" in vars(cls):
            raise TypeError(
                f"{power.xmlid}: {cls.__name__} prices its Active Points by "
                "its own rule, not through _active_cost_where, so its Damage "
                "Classes cannot be counted; move its pricing onto that core")
    keep = lambda m: any(a.matches(m) for a in counts)
    return power._active_cost_where(keep, keep) / 5.0


def damage_advantage(power, counts: tuple[DamageAdvantage, ...]) -> float:
    """The total of a purchase's Advantages that directly affect how the
    victim takes damage, by the GM's list ``counts`` (6E2 98): which column
    its Damage Classes are in (`shift_damage_classes`)."""
    keep = lambda m: any(a.matches(m) for a in counts)
    return power._advantages_where(keep, keep)


#: Damaging attacks of 10 Character Points a die: 1 DC is ½d6 (6E2 97).
_TEN_POINTS_A_DIE = frozenset({"EGOATTACK"})


def damage_class_column(power, counts: tuple[DamageAdvantage, ...]) -> float:
    """The column of 6E2 101 a purchase's Damage Classes are in: its
    Advantages that count (`damage_advantage`), or, for a Mental Blast, the
    Advantage that would bring a 5-point die to the same price. At 10 points
    a die it is in the +1 column before any Advantage (6E2 97)."""
    advantage = damage_advantage(power, counts)
    if (power.xmlid or "").upper() in _TEN_POINTS_A_DIE:
        return 2 * (1 + advantage) - 1
    return advantage
