"""A purchase named by XMLID, made into a build element from the template.

The builder's second layer (two-databases spec §4a). An AI building an NPC,
a base or equipment (Peter, 2026-11-24) names what it wants — "Energy
Blast, 8 levels, 0 END" — and never writes a build doc by hand. The
purchase made here (a curated build-doc object, see `edits`)
states only what the purchase CHOSE: XMLID, levels, name, option, and its
adders and modifiers. Every cost is left to the template, which the loader
merges in exactly as it does for an HD-saved file (HDC stores only
overrides). So there is no cost number here to drift from the engine.

NAMED OR REFUSED. Every XMLID and option must exist in the template the
build is costed against, or the purchase is refused by name
(`NotInTemplate`). Whether a modifier is LEGAL on this power is the
validation layer's question (`kirby_cost.validation`), asked of the costed
build, not this one's.

NO DEFAULTS. Every `Purchase` and `Pick` field is required: a purchase with
no option says ``option=None``, one with no modifiers says
``modifiers=()``.

DEFINED OR REFUSED. What the player must define when buying (an AVAD's
defense, the circumstances of a Deadly Blow or a Conditional Power) is said
in the purchase, or it is refused by name (Peter, 2026-12-15: "you always
need to define circumstances"). See `_definition`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Any

from kirby_cost.builder.edits import Add, EditConflict, Obj, ids
from kirby_cost.io.build_json import Section


class NotInTemplate(EditConflict):
    """A purchase names something the template does not define."""


class RemovedFromCampaign(EditConflict):
    """A purchase names something the active campaign removed
    (`CampaignRules.remove`)."""


def _not_removed(owner: str, xmlid: str) -> None:
    """Refuse ``xmlid`` when the active campaign removed it (Peter,
    2026-12-02: a GM removes a power "using our override system")."""
    from kirby_cost.core.context import EngineContext
    rules = EngineContext.campaign_rules()
    if rules is not None and rules.is_removed(xmlid):
        what = xmlid if owner == xmlid else f"{owner}: {xmlid}"
        raise RemovedFromCampaign(f"{what} is removed from this campaign")


class Kind(Enum):
    """What a purchase is: where the template defines it, and the build
    section it goes in."""

    POWER = ("powers", Section.POWERS)
    EQUIPMENT = ("powers", Section.EQUIPMENT)
    SKILL = ("skills", Section.SKILLS)
    PERK = ("perks", Section.PERKS)
    TALENT = ("talents", Section.TALENTS)
    COMPLICATION = ("disadvantages", Section.COMPLICATIONS)

    @property
    def template_section(self) -> str:
        return self.value[0]

    @property
    def build_section(self) -> Section:
        return self.value[1]


@dataclass(frozen=True)
class Pick:
    """An adder or modifier on a purchase: its XMLID, levels and option."""

    xmlid: str
    levels: int
    option: str | None


@dataclass(frozen=True)
class AliasedPick(Pick):
    """A modifier whose chosen option carries HD's OPTION_ALIAS: the number
    HD records beside a band option (STR Minimum's band "9-13" with the
    alias "12" is the STR Min itself). Same shape as `DefensePurchase`: a
    subclass with a required field, so plain `Pick` gains no optional one.

    The alias is NOT checked against the option's band: STRMINIMUM's "4-8"
    with the alias "12" is accepted, so callers keep the two consistent.
    A modifier only, and never a definition: what the player must define is a
    `DefinedPick`, which is checked."""

    alias: str


@dataclass(frozen=True)
class DefinedPick(Pick):
    """An adder or modifier the player must define, with the definition: the
    defense of an AVAD, the circumstances of a Conditional Power, how a
    Transform heals. Required wherever something is left to define and
    refused where nothing is; the builder knows which, and writes it where
    Hero Designer keeps it (`_definition`)."""

    definition: str


@dataclass(frozen=True)
class NestedPick(Pick):
    """An adder that is a GROUP and is bought through its children: a
    specific Weapon Familiarity is HANDGUNS under the SMALLARMS group
    (6E1 p.94). Same shape as `AliasedPick`: a subclass with a required
    field, so plain `Pick` gains no optional one. Each child is checked
    against the group's own sub-adders in the template. As HD writes a lone
    specific weapon kind, the group adder is left unselected and the child
    is the one selected.

    Refused when made (ValueError naming the group): no children, which
    would write a group that buys nothing, and a child named twice. Both
    are refused from the start so that refusing them is never a breaking
    change later."""

    picks: tuple[Pick, ...]

    def __post_init__(self) -> None:
        if not self.picks:
            raise ValueError(
                f"the group adder {self.xmlid} picks no children: a NestedPick "
                f"is bought through at least one of its sub-adders")
        seen: set[str] = set()
        for child in self.picks:
            if child.xmlid in seen:
                raise ValueError(
                    f"the group adder {self.xmlid} picks {child.xmlid} twice")
            seen.add(child.xmlid)


@dataclass(frozen=True)
class Purchase:
    """One thing bought, by XMLID."""

    kind: Kind
    xmlid: str
    levels: int
    name: str
    option: str | None
    adders: tuple[Pick, ...]
    modifiers: tuple[Pick, ...]
    #: What the purchase must SAY: what the template's INPUTLABEL asks for
    #: (an attack's "Vs.", PD or ED; a Hunted's name; a Psychological
    #: Complication's limitation) or what fills the blank in its option (a
    #: Deadly Blow's circumstances). Required where something is left to
    #: define, refused where nothing is, and then None.
    input: str | None


#: The powers whose LEVELS are a defence split across PD, ED, Mental and
#: Power Defense (6E1 p.275: "A character must specify which types of defense
#: his Resistant Protection provides ... when he buys" it). The build doc's
#: own fields for the split (`io.build_json._TYPED_ATTR`).
SPLIT_DEFENCES = frozenset({"FORCEFIELD", "DAMAGERESISTANCE"})


@dataclass(frozen=True)
class DefensePurchase(Purchase):
    """A defence bought with its split stated: the PD, ED, Mental and Power
    Defense it provides, which must add up to its ``levels``. Required for
    `SPLIT_DEFENCES` and refused on anything else."""

    pd: int
    ed: int
    md: int
    powd: int


#: The input labels that name an attack's defence: the PD/ED choice combat
#: resolves the attack against (6E2: an attack is stopped by PD or ED).
_VERSUS = frozenset({"VS.", "VERSUS"})


#: A blank the template leaves in its own text for the player to fill:
#: "[very limited circumstances]", "vs. [a specific group of characters]".
#: Not one: HD's level token ("[LVL]"), a number range ("[3-4] people") and
#: Invisible Power Effects' "[default/no change]", which are already said.
_BLANK = re.compile(r"\[(?!LVL\]|default/|\d)[^\]]+\]", re.IGNORECASE)

#: Modifiers the BOOK has the player define where the template's option only
#: prices the answer ("Power does not work in Common Circumstances" does not
#: say which): the options that leave it unsaid, and the printed page. Their
#: other options ("Power Only Works In Darkness") are definitions already.
_BOOK_DEFINED: dict[str, tuple[frozenset[str], str]] = {
    "LIMITEDPOWER": (frozenset("123456"), "6E1 p.382"),
    "CONDITIONALPOWER": (frozenset({"VERYUNCOMMON", "UNCOMMON", "COMMON", "VERYCOMMON",
                                    "EXTREMELYCOMMON", "UBIQUITOUS"}), "6E1 p.382"),
    "LIMITEDSPECIALEFFECT": (frozenset({"VERYCOMMON", "COMMON", "UNCOMMON"}), "6E1 p.143"),
    "ONLYAGAINSTLIMITEDTYPE": (frozenset({"RARE", "UNCOMMON", "COMMON", "VERYCOMMON"}),
                               "6E1 p.183"),
    "SIDEEFFECTS": (frozenset({"MINOR", "MAJOR", "EXTREME"}), "6E1 p.394"),
    "TRIGGER": (frozenset({"SET"}), "6E1 p.349"),
}


def _label(entry: Any) -> str:
    """The template's INPUTLABEL: an adder template holds it as a field, the
    rest among their attributes."""
    return (getattr(entry, "input_label", "")
            or (getattr(entry, "attributes", None) or {}).get("INPUTLABEL") or "").strip()


def _left_to_define(xmlid: str, option: str, text: str) -> str | None:
    """What ``option`` leaves the player to define, or None: the blank in its
    text, an empty text, or a price band the book has the player define."""
    if not text.strip():
        return "what it is"
    blank = _BLANK.search(text)
    if blank:
        return blank.group(0)
    banded, page = _BOOK_DEFINED.get(xmlid, (frozenset(), ""))
    return f"{text!r} ({page})" if option in banded else None


def _bare(text: str) -> str:
    return text.strip().strip("[]()").strip().casefold()


def _definition(owner: str, xmlid: str, option: str | None, said: str | None,
                entry: Any) -> dict[str, str]:
    """``said``, written where Hero Designer keeps it, or refused: missing
    where something is left to define, given where nothing is, or only the
    template's own words back.

    * the template asks with a label (INPUTLABEL): ``input``;
    * its chosen option leaves a blank: ``option_alias``, the blank filled;
    * its own name holds the blank ("Cannot Be Used With [specific combat
      maneuver]"): ``alias``, the blank filled.
    """
    what = xmlid if owner == xmlid else f"{owner}: {xmlid}"
    said = (said or "").strip()
    label = _label(entry)
    if label:
        if not said:
            raise ValueError(f"{what}: the template asks for {label!r}; "
                             f"the purchase must say it")
        if label.upper() in _VERSUS:
            if said.upper() not in ("PD", "ED"):
                raise ValueError(f"{what}: {label} must be PD or ED, not {said!r}")
            said = said.upper()
        return {"input": said}

    options = getattr(entry, "options", None) or {}
    texts = {o: (t.display or t.alias or "") for o, t in options.items()}
    display = (getattr(entry, "display", "")
               or (getattr(entry, "attributes", None) or {}).get("DISPLAY") or "")
    if option is None and any(_left_to_define(xmlid, o, t) for o, t in texts.items()):
        raise ValueError(f"{what}: names no option (it has {sorted(options)}), so "
                         f"nothing says how far it reaches")
    field, text = (("option_alias", texts[option]) if option is not None
                   else ("alias", display))
    left = (_left_to_define(xmlid, option, text) if option is not None
            else (m.group(0) if (m := _BLANK.search(text)) else None))
    if left is None:
        if said:
            raise ValueError(f"{what}: takes no input (it leaves nothing to define)")
        return {}
    blank = _BLANK.search(text)
    if not said or _bare(said) in {_bare(text), _bare(blank.group(0)) if blank else ""}:
        raise ValueError(f"{what}: the player must define {left} when buying it")
    filled = text[:blank.start()] + said + text[blank.end():] if blank else said
    return {field: filled}


def _alias(entry: Any) -> dict[str, str]:
    """The template's name for the thing, as HD saves it (ALIAS). Only a
    literal one: a display with a token in it ("Deadly Blow: +[LVL]d6") is
    HD's to fill in, not the builder's."""
    display = ((getattr(entry, "attributes", None) or {}).get("DISPLAY") or "").strip()
    return {"alias": display} if display and "[" not in display else {}


def _split(purchase: Purchase) -> dict[str, int]:
    """The split's build-doc fields, or nothing; refuses a defence with no
    split, a split on anything else, and a split that does not add up."""
    split = isinstance(purchase, DefensePurchase)
    if purchase.xmlid in SPLIT_DEFENCES and not split:
        raise ValueError(
            f"{purchase.xmlid}: a defence names its split (PD, ED, Mental, Power "
            f"Defense) when it is bought (6E1 p.275); buy it as a DefensePurchase")
    if not split:
        return {}
    if purchase.xmlid not in SPLIT_DEFENCES:
        raise ValueError(f"{purchase.xmlid}: not a defence, so it takes no split")
    total = purchase.pd + purchase.ed + purchase.md + purchase.powd
    if total != purchase.levels:
        raise ValueError(
            f"{purchase.xmlid}: the split ({purchase.pd} PD, {purchase.ed} ED, "
            f"{purchase.md} MD, {purchase.powd} POWD) does not add up to its "
            f"{purchase.levels} levels")
    return {"pd_levels": purchase.pd, "ed_levels": purchase.ed,
            "md_levels": purchase.md, "powd_levels": purchase.powd}


class _IdMint:
    """New HD IDs for one build: above every numeric ID it holds, so they
    cannot collide and are the same on every run (HD's own are millisecond
    timestamps, numeric)."""

    def __init__(self, doc: dict) -> None:
        numeric = [int(i) for i in ids(doc) if str(i).isdigit()]
        self._next = (max(numeric) if numeric else 0) + 1

    def __call__(self) -> str:
        out, self._next = str(self._next), self._next + 1
        return out


def _option(owner: str, what: str, option: str | None,
            options: Any) -> dict[str, str]:
    if option is None:
        return {}
    if option not in (options or {}):
        raise NotInTemplate(
            f"{owner}: the template has no option {option!r} for {what} "
            f"(it has {sorted(options or {})})")
    return {"option_id": option}


def _pick(owner: str, pick: Pick, entry: Any) -> Obj:
    out = {"xmlid": pick.xmlid, "levels": pick.levels,
           **_option(owner, pick.xmlid, pick.option,
                     getattr(entry, "options", None))}
    if not isinstance(pick, AliasedPick):
        said = pick.definition if isinstance(pick, DefinedPick) else None
        out.update(_definition(owner, pick.xmlid, pick.option, said, entry))
    else:
        if pick.option is None:
            raise ValueError(
                f"{owner}: {pick.xmlid} carries an option alias but names no option")
        if _label(entry) or _left_to_define(
                pick.xmlid, pick.option, entry.options[pick.option].display):
            raise ValueError(f"{owner}: {pick.xmlid} is the player's to define; "
                             f"buy it as a DefinedPick")
        out["option_alias"] = pick.alias
    return out


def _modifier(owner: str, pick: Pick, entry: Any) -> Obj:
    """A modifier as HD saves one. With no option to price it, its price is
    the template's own (BASECOST), which the loader takes from what the file
    states: left out, a Constant or Only In Heroic Identity cost nothing."""
    out = _pick(owner, pick, entry)
    if pick.option is None and entry.base_cost:
        out["base_cost"] = entry.base_cost
    return out


def _adder(owner: str, pick: Pick, entry: Any) -> Obj:
    """An adder as HD saves one: its chosen option's cost FROM THE TEMPLATE,
    and HD's REQUIRED flag. The loader takes an adder's cost from what the
    file states (HD always states it), so an option written without its cost
    was priced at the adder's bare default: a Common, Total Psychological
    Complication came out at 5 points, not 20 (6E1 p.426)."""
    if isinstance(pick, AliasedPick):
        raise ValueError(
            f"{owner}: the adder {pick.xmlid} carries an option alias, the number of "
            f"a modifier's band; what an adder leaves to define is a DefinedPick")
    adder = _pick(owner, pick, entry)
    if pick.option is not None:
        adder["base_cost"] = entry.options[pick.option].base_cost
    if getattr(entry, "required", False):
        adder["required"] = True
    if isinstance(pick, NestedPick):
        adder["adders"] = [_child(owner, pick.xmlid, child, entry) for child in pick.picks]
        adder["selected"] = False
    else:
        # A template adder is a CHOICE in HD, counted only when selected
        # (every HD-saved adder states SELECTED="YES"). Stating it is the
        # purchase's choice, not a cost.
        adder["selected"] = True
    return adder


def _child(owner: str, parent: str, child: Pick, parent_entry: Any) -> Obj:
    """A nested adder under ``parent``, checked against the parent's own
    sub-adders; HD states its price (BASECOST) and selects it."""
    offered = getattr(parent_entry, "adders", None) or {}
    if child.xmlid not in offered:
        raise NotInTemplate(
            f"{owner}: the adder {parent} has no sub-adder {child.xmlid!r} "
            f"(it has {sorted(offered)})")
    _not_removed(owner, child.xmlid)
    sub = _adder(f"{owner}: {parent}", child, offered[child.xmlid])
    sub.setdefault("base_cost", offered[child.xmlid].base_cost)
    return sub


def _required_adders(purchase: Purchase, offered: dict) -> None:
    """Refuse a purchase that leaves out an adder the template REQUIRES: the
    choice is the purchase's to make, never a default (6E1 p.426: a
    Psychological Complication is priced by its frequency AND intensity)."""
    chosen = {pick.xmlid for pick in purchase.adders}
    missing = sorted(x for x, entry in offered.items()
                     if getattr(entry, "required", False) and x not in chosen)
    if missing:
        raise ValueError(
            f"{purchase.xmlid}: the template requires the adders {missing}; "
            f"the purchase must choose them")


def _this_edition(template, xmlid: str) -> None:
    """Refuse what only the earlier-edition template beside the 6E one
    defines: the provider loads it to READ old characters, and a new one is
    built from 6E alone (Two-Weapon Fighting (Ranged) priced at 0 under 6E,
    2026-11-30)."""
    if template.from_an_earlier_edition(xmlid):
        raise NotInTemplate(
            f"{xmlid}: defined only by an earlier edition's template, not 6E's")


def element(purchase: Purchase, *, template, mint) -> Obj:
    """The build element for ``purchase``, every name checked against
    ``template`` (a `TemplateProvider`)."""
    kind = purchase.kind
    entry = template.get_template_data(purchase.xmlid, kind.template_section)
    if entry is None or entry.xmlid != purchase.xmlid:
        raise NotInTemplate(
            f"{purchase.xmlid}: not a {kind.template_section[:-1]} in the template")
    _this_edition(template, purchase.xmlid)
    _not_removed(purchase.xmlid, purchase.xmlid)
    obj: Obj = {"id": mint(), "xmlid": purchase.xmlid,
                "levels": purchase.levels, "name": purchase.name,
                # Its price as HD saves it (BASECOST, on every element HD
                # writes): a flat-cost Skill has no other source, and
                # Two-Weapon Fighting came out at 0 without it.
                "base_cost": entry.base_cost,
                **_option(purchase.xmlid, purchase.xmlid, purchase.option,
                          entry.options),
                **_split(purchase),
                **_alias(entry),
                **_definition(purchase.xmlid, purchase.xmlid, purchase.option,
                              purchase.input, entry)}
    if kind is Kind.SKILL:
        # The doc's own marker (`Skill.to_build_dict`): the rebuild writes a
        # SKILL element, so the loader dispatches through the skill registry.
        obj["skill"] = True
    _required_adders(purchase, entry.adders or {})
    adders: list[Obj] = []
    for pick in purchase.adders:
        offered = entry.adders or {}
        if pick.xmlid not in offered:
            raise NotInTemplate(
                f"{purchase.xmlid}: the template gives it no adder {pick.xmlid!r}")
        _not_removed(purchase.xmlid, pick.xmlid)
        adders.append(_adder(purchase.xmlid, pick, offered[pick.xmlid]))
    modifiers: list[Obj] = []
    for pick in purchase.modifiers:
        mod = template.get_template_data(pick.xmlid, "modifiers")
        if mod is None or mod.xmlid != pick.xmlid:
            raise NotInTemplate(f"{pick.xmlid}: not a modifier in the template")
        _this_edition(template, pick.xmlid)
        _not_removed(purchase.xmlid, pick.xmlid)
        modifiers.append(_modifier(purchase.xmlid, pick, mod))
    if adders:
        obj["adders"] = adders
    if modifiers:
        obj["modifiers"] = modifiers
    return obj


def buy(doc: dict, purchase: Purchase, *, template) -> Add:
    """The `Add` edit that buys ``purchase`` into ``doc``'s build, with an ID
    new to it. Apply it with `apply` (alone or among other edits)."""
    return Add(purchase.kind.build_section,
               element(purchase, template=template, mint=_IdMint(doc)))


@dataclass(frozen=True)
class Slot:
    """One power in a Multipower: the purchase, and whether the slot is
    fixed (HD's ULTRA_SLOT: it pays a tenth of its Active Points) or
    variable (a fifth)."""

    purchase: Purchase
    fixed: bool


@dataclass(frozen=True)
class MultipowerPurchase:
    """A Multipower: its reserve, the modifiers common to every slot, and
    its slots. A Multipower is no template entry (HD builds it in code), so
    the builder writes what HD's own file holds for one: the reserve as
    BASECOST, and each slot naming it as ``parent``. Peter, 2026-12-02 ("gm's
    list should not be constrained"): a GM's gear list may hold one."""

    kind: Kind
    name: str
    reserve: int
    modifiers: tuple[Pick, ...]
    slots: tuple[Slot, ...]

    def __post_init__(self) -> None:
        _framework_checks("Multipower", self.kind, self.modifiers, self.slots, "slots")
        if not isinstance(self.reserve, int) or self.reserve <= 0:
            raise ValueError(f"a Multipower's reserve is a positive number, not {self.reserve!r}")
        if not self.slots:
            raise ValueError("a Multipower holds at least one slot")
        for slot in self.slots:
            if not isinstance(slot, Slot):
                raise ValueError(f"not a Slot: {slot!r}")
            if slot.purchase.kind is not self.kind:
                raise ValueError(
                    f"slot {slot.purchase.xmlid} ({slot.purchase.name!r}) is a "
                    f"{slot.purchase.kind.name} purchase in a {self.kind.name} Multipower")


def _framework_modifiers(xmlid: str, picks: tuple[Pick, ...], template) -> Obj:
    """A framework's common modifiers, each checked as a purchase's are."""
    modifiers: list[Obj] = []
    for pick in picks:
        mod = template.get_template_data(pick.xmlid, "modifiers")
        if mod is None or mod.xmlid != pick.xmlid:
            raise NotInTemplate(f"{pick.xmlid}: not a modifier in the template")
        _this_edition(template, pick.xmlid)
        _not_removed(xmlid, pick.xmlid)
        modifiers.append(_modifier(xmlid, pick, mod))
    return {"modifiers": modifiers} if modifiers else {}


def _framework_checks(what: str, kind: Kind, modifiers, held, held_name: str) -> None:
    if kind not in (Kind.POWER, Kind.EQUIPMENT):
        raise ValueError(f"a {what} is bought in POWER or EQUIPMENT, not {kind.name}")
    if not isinstance(held, tuple) or not isinstance(modifiers, tuple):
        raise ValueError(f"a {what}'s {held_name} and modifiers are each a tuple")


def buy_multipower(doc: dict, purchase: MultipowerPurchase, *, template) -> list[Add]:
    """The `Add` edits that buy ``purchase`` into ``doc``'s build: the
    framework first, then each slot naming it. Apply them together, in order."""
    _not_removed("MULTIPOWER", "MULTIPOWER")
    mint = _IdMint(doc)
    framework: Obj = {"id": mint(), "xmlid": "MULTIPOWER", "name": purchase.name,
                      "base_cost": float(purchase.reserve),
                      **_framework_modifiers("MULTIPOWER", purchase.modifiers, template)}
    section = purchase.kind.build_section
    edits = [Add(section, framework)]
    for slot in purchase.slots:
        obj = element(slot.purchase, template=template, mint=mint)
        edits.append(Add(section, {**obj, "parent": framework["id"],
                                   "ultra_slot": slot.fixed}))
    return edits




@dataclass(frozen=True)
class CompoundPurchase:
    """A Compound Power: two or more powers bought as one (6E1 p.119). It is
    no template entry (HD builds it in code), so the builder writes what HD's
    own file holds: a COMPOUNDPOWER object (BASECOST 0, as the authored
    fixtures carry it) with each part nested inside it. The build doc nests
    them as ``sub_powers`` (a flat ``parent`` reads back as separate
    purchases; only a framework's slots are linked that way). Its cost is the parts' costs, priced by the
    engine. A GM's gear list may hold one (Peter, 2026-12-02: "gm's list
    should not be constrained")."""

    kind: Kind
    name: str
    parts: tuple[Purchase, ...]

    def __post_init__(self) -> None:
        _framework_checks("Compound Power", self.kind, (), self.parts, "parts")
        if len(self.parts) < 2:
            raise ValueError("a Compound Power is two or more powers (6E1 p.119), "
                             f"not {len(self.parts)}")
        for part in self.parts:
            if not isinstance(part, Purchase):
                raise ValueError(f"not a Purchase: {part!r}")
            if part.kind is not self.kind:
                raise ValueError(
                    f"{part.xmlid} ({part.name!r}) is a {part.kind.name} purchase "
                    f"in a {self.kind.name} Compound Power")


def buy_compound(doc: dict, purchase: CompoundPurchase, *, template) -> list[Add]:
    """The one `Add` that buys ``purchase`` into ``doc``'s build: the
    COMPOUNDPOWER carrying its parts, in order, as ``sub_powers``. A list,
    like `buy_multipower`'s, so callers apply every purchase alike."""
    _not_removed("COMPOUNDPOWER", "COMPOUNDPOWER")
    mint = _IdMint(doc)
    compound: Obj = {"id": mint(), "xmlid": "COMPOUNDPOWER", "name": purchase.name,
                     "base_cost": 0.0}
    parts = [element(part, template=template, mint=mint) for part in purchase.parts]
    return [Add(purchase.kind.build_section, {**compound, "sub_powers": parts})]


@dataclass(frozen=True)
class VariablePowerPoolPurchase:
    """A Variable Power Pool: its pool, its control (HD's CONTROLCOST
    levels, priced 1 point per 2), the modifiers on the pool, and what it
    holds now. Peter, 2026-12-02: "vpp lists yes". No template entry (HD
    builds it in code), so the builder writes what HD's file holds: the
    pool as LEVELS, the required CONTROLCOST adder, each content naming
    the pool as ``parent``. A pool may hold nothing."""

    kind: Kind
    name: str
    pool: int
    control: int
    modifiers: tuple[Pick, ...]
    contents: tuple[Purchase, ...]

    def __post_init__(self) -> None:
        _framework_checks("Variable Power Pool", self.kind, self.modifiers,
                          self.contents, "contents")
        if not isinstance(self.pool, int) or self.pool <= 0:
            raise ValueError(f"a VPP's pool is a positive number, not {self.pool!r}")
        if not isinstance(self.control, int) or self.control <= 0:
            raise ValueError(f"a VPP's control is a positive number, not {self.control!r}")
        for power in self.contents:
            if not isinstance(power, Purchase):
                raise ValueError(f"not a Purchase: {power!r}")
            if power.kind is not self.kind:
                raise ValueError(
                    f"{power.xmlid} ({power.name!r}) is a {power.kind.name} purchase "
                    f"in a {self.kind.name} VPP")


def buy_variable_power_pool(doc: dict, purchase: VariablePowerPoolPurchase, *,
                            template) -> list[Add]:
    """The `Add` edits that buy ``purchase`` into ``doc``'s build: the pool
    first, then each power it holds. Apply them together, in order."""
    _not_removed("VPP", "VPP")
    mint = _IdMint(doc)
    pool: Obj = {"id": mint(), "xmlid": "VPP", "name": purchase.name,
                 "levels": purchase.pool,
                 "adders": [{"xmlid": "CONTROLCOST", "levels": purchase.control,
                             "selected": True, "required": True}],
                 **_framework_modifiers("VPP", purchase.modifiers, template)}
    section = purchase.kind.build_section
    edits = [Add(section, pool)]
    for power in purchase.contents:
        edits.append(Add(section, {**element(power, template=template, mint=mint),
                                   "parent": pool["id"]}))
    return edits

__all__ = ["AliasedPick", "CompoundPurchase", "DefinedPick", "Kind", "MultipowerPurchase", "NestedPick", "NotInTemplate", "RemovedFromCampaign", "Pick", "Purchase",
           "Slot", "VariablePowerPoolPurchase", "buy", "buy_compound", "buy_multipower",
           "buy_variable_power_pool", "element"]
