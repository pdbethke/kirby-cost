"""The two Talents that add Damage Classes to a weapon: Deadly Blow (6E1 113)
and Weaponmaster (6E1 116).

Each level adds +3 DCs to Killing Attacks made with weapons, HKAs or RKAs as
the character chose when buying it. They differ in what limits them: a
Weaponmaster by the WEAPON, a Deadly Blow by the CIRCUMSTANCES (a kind of
target, a Surprised one), never by the weapon (6E1 113).

HD stores neither choice as data. HKA or RKA is in the Talent's name, or in
the option for the widest Weaponmaster; the weapons or the circumstances are
free text in the option's alias. The weapons are matched by their whole
names, and words that exclude something settle nothing; circumstances are not
read at all, since they are about a target this engine does not have. What
the words cannot settle is `Reach.UNKNOWN` or `BoughtFor.UNSAID`, as with a
Combat Skill Level (`engine.csl`): the builder reports it, a fight does not
count it, and nobody guesses.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from kirby_cost.engine.csl import Reach

#: 6E1 113, 116: Damage Classes a level.
DCS_PER_LEVEL = 3


@dataclass(frozen=True)
class DCTalent:
    xmlid: str
    called: str
    page: str


DEADLY_BLOW = DCTalent("DEADLYBLOW", "Deadly Blow", "6E1 113")
WEAPONMASTER = DCTalent("WEAPON_MASTER", "Weaponmaster", "6E1 116")
_BY_XMLID = {t.xmlid: t for t in (DEADLY_BLOW, WEAPONMASTER)}

#: The widest Weaponmaster: every HTH, or every Ranged, Killing weapon.
_WIDEST = {"ANYHTH", "ANYRANGED"}


class BoughtFor(Enum):
    HKA = "hka"
    RKA = "rka"
    #: Defined for Normal Damage weapons instead, which 6E1 113 and 116 allow;
    #: which ones is in the words.
    NORMAL_DAMAGE = "normal damage"
    #: The build does not say HKA or RKA, or says both.
    UNSAID = "unsaid"


def dc_talent_of(obj) -> DCTalent | None:
    """Which of the two this purchase is, or None."""
    return _BY_XMLID.get((getattr(obj, "xmlid", "") or "").upper())


def option_of(talent) -> str:
    option = getattr(talent, "_selected_option", None)
    return (getattr(option, "xmlid", None) or getattr(talent, "option_id", None) or "").upper()


def words_of(talent) -> str:
    """The player's definition: its weapons, or its circumstances."""
    return getattr(talent, "source_option_alias", None) or ""


def bought_for(talent) -> BoughtFor:
    # A Weaponmaster's definition names its weapons, so it may say HKA; a
    # Deadly Blow's names its circumstances ("against normal humans"), which
    # say nothing here.
    kind = dc_talent_of(talent)
    text = " ".join(filter(None, (
        talent.name, getattr(talent, "alias", None), getattr(talent, "input", None),
        words_of(talent) if kind is WEAPONMASTER else None))).upper()
    if re.search(r"\bNORMAL[- ](DAMAGE|WEAPON|ATTACK)", text):
        return BoughtFor.NORMAL_DAMAGE
    option = option_of(talent)
    hka = option == "ANYHTH" or bool(re.search(r"\bHKAS?\b|HAND[- ]TO[- ]HAND", text))
    rka = option == "ANYRANGED" or bool(re.search(r"\bRKAS?\b|RANGED", text))
    if not hka and not rka and re.search(r"\bNORMAL\b", text):
        return BoughtFor.NORMAL_DAMAGE
    if hka == rka:
        return BoughtFor.UNSAID
    return BoughtFor.HKA if hka else BoughtFor.RKA


#: Words that take something out of what is named: "all swords except ...".
_EXCLUDES = re.compile(
    r"\b(except|excepting|excluding|but|not|no|non|without|never|other than|apart from)\b",
    re.IGNORECASE)
#: What may stand right before a weapon's name, and right after it, without
#: being part of a longer name ("Long Swords", "sword canes").
_BEFORE = frozenset(
    "with using use uses for a an the any all every each both his her their its my "
    "and or only hka hkas rka rkas killing normal damage weapon weapons".split())
_AFTER = frozenset("and or only as if when while in he she they".split())


def _side(talent) -> str | None:
    """Hand-To-Hand or Ranged, for one defined for Normal Damage weapons;
    None when it says neither, and so reaches both."""
    text = " ".join(filter(None, (talent.name, getattr(talent, "alias", None),
                                  getattr(talent, "input", None)))).upper()
    option = option_of(talent)
    hth = option == "ANYHTH" or bool(re.search(r"\bHTH\b|HAND[- ]TO[- ]HAND", text))
    ranged = option == "ANYRANGED" or bool(re.search(r"\bRANGED\b", text))
    return None if hth == ranged else "hth" if hth else "ranged"


def damage_reach(talent, *, xmlid: str, killing: bool, ranged: bool) -> Reach:
    """Whether the Talent was bought for this kind of weapon: HKAs or RKAs by
    the Power the weapon is (6E1 113, 116), so an HKA bought with Ranged is
    an HKA; or Normal Damage weapons instead. UNKNOWN when the build does not
    say. A Killing weapon that is neither Power goes by whether it is Ranged."""
    wanted = bought_for(talent)
    if wanted is BoughtFor.NORMAL_DAMAGE:
        side = _side(talent)
        return (Reach.YES if not killing and side in (None, "ranged" if ranged else "hth")
                else Reach.NO)
    if not killing:
        return Reach.NO
    if wanted is BoughtFor.UNSAID:
        return Reach.UNKNOWN
    is_rka = xmlid.upper() == "RKA" or (xmlid.upper() != "HKA" and ranged)
    return Reach.YES if (wanted is BoughtFor.RKA) == is_rka else Reach.NO


def _names(said: str, labels) -> bool:
    """Whether the words name this weapon, by its whole name, singular or
    with a plain plural: "only with swords" names a Sword. "Only with
    shotguns" does not name a Gun, nor "only with Long Swords" a plain Sword,
    and words that exclude anything are left to be reported."""
    if _EXCLUDES.search(said):
        return False
    for name in filter(None, ((label or "").strip() for label in labels)):
        for m in re.finditer(rf"\b{re.escape(name)}(?:e?s)?\b", said, re.IGNORECASE):
            before = re.search(r"([\w'-]+)\s*$", said[:m.start()])
            after = re.match(r"\s*([\w'-]+)", said[m.end():])
            if ((before is None or before.group(1).lower() in _BEFORE)
                    and (after is None or after.group(1).lower() in _AFTER)):
                return True
    return False


def labels_of(weapon) -> tuple[str, ...]:
    """What a weapon goes by: its own name, and those of the Compound Power
    it is a part of (a weapon with several parts is one, 6E1 119) and of its
    framework. A folder's name is not a weapon's."""
    from kirby_cost.io.framework_access import framework_kind
    from kirby_cost.model.modifiers import enclosing_purchases

    around = [p for p in enclosing_purchases(weapon) if framework_kind(p) is not None
              or (getattr(p, "xmlid", "") or "").upper() == "COMPOUNDPOWER"]
    return tuple(p.name for p in (weapon, *around) if getattr(p, "name", None))


def weapon_reach(talent, labels) -> Reach:
    """Whether the Talent covers a weapon going by ``labels``
    (`labels_of`). YES for every weapon for a Deadly Blow and the widest
    Weaponmaster; a narrow Weaponmaster is YES for a weapon its words name
    and UNKNOWN otherwise (is a sabre one of "swords"?)."""
    if dc_talent_of(talent) is DEADLY_BLOW or option_of(talent) in _WIDEST:
        return Reach.YES
    return Reach.YES if _names(words_of(talent), labels) else Reach.UNKNOWN


__all__ = ["DCS_PER_LEVEL", "DEADLY_BLOW", "WEAPONMASTER", "BoughtFor", "DCTalent",
           "bought_for", "damage_reach", "dc_talent_of", "labels_of",
           "option_of", "weapon_reach", "words_of"]
