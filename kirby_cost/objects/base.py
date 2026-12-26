"""
GenericObject base class for kirby-cost.

Converted from com.hero.objects.GenericObject.java

This is the base class for all purchasable items in Hero Designer:
- Powers
- Skills
- Perks
- Talents
- Complications
- Modifiers
- Adders

All cost calculations are based on this class.
"""

import copy
import math
from typing import ClassVar, Optional, List, TYPE_CHECKING
from abc import ABC

from kirby_cost.util.rounder import round_half_down, round_half_up, round_up
from kirby_cost.io.xml_utility import XMLUtility
from kirby_cost.engine.cost import CostMixin, ENHANCER_DEFS
from kirby_cost.engine.modifiers import ModifierMixin
from kirby_cost.engine.serialize import SerializationMixin
from kirby_cost.engine.deserialize import DeserializationMixin
from kirby_cost.engine.xml_attrs import XMLAttr, XMLAttrsMixin, XMLField

if TYPE_CHECKING:
    from kirby_cost.objects.adder import Adder
    from kirby_cost.objects.modifier import Modifier
    from kirby_cost.objects.list import List as HeroList

#: Fields whose XML attribute name is NOT the de-underscored upper-case form.
#: `uses_end` is gated on "END", not "USESEND" -- derive it and a campaign's
#: forced override silently misses the guard, leaving the document's own
#: value to win with no error. Add to this map, don't trust the derivation,
#: whenever a new field's XML name diverges from its Python name.
_XML_NAME_OVERRIDES = {"uses_end": "END"}


class GenericObject(CostMixin, ModifierMixin, XMLAttrsMixin,
                    DeserializationMixin, SerializationMixin, ABC):
    """
    Base class for all purchasable items in Hero Designer.
    
    Handles:
    - Base cost calculations
    - Active cost calculations (with advantages)
    - Real cost calculations (with limitations)
    - END cost calculations
    - Level-based cost calculations
    - Adder and modifier management
    """

    #: Every attribute an HDC element carries, declared once. The loader reads
    #: these and the serializer writes them, so the two cannot drift apart.
    #: Cost-bearing attributes with side effects (MINCOST sets min_set,
    #: BASECOST records whether the XML supplied it) keep their bespoke read in
    #: _init and are declared read=False — the inventory stays single even
    #: where the reader is not.
    #: Declared AS the fields that hold them. The XML name stays explicit —
    #: nothing derives POSITION from `position` or SHOW_ACTIVE_COST from
    #: `display_active_cost`, because no rule connects them.
    position = XMLField("POSITION", "int", default=0)
    multiplier = XMLField("MULTIPLIER", "float", default=1.0)
    graphic = XMLField("GRAPHIC", default="")
    color = XMLField("COLOR", default="")
    sfx = XMLField("SFX", default="")
    display_active_cost = XMLField("SHOW_ACTIVE_COST", "yesno", default=False)
    include_notes_in_printout = XMLField("INCLUDE_NOTES_IN_PRINTOUT", "yesno",
                                         default=False)
    comments = XMLField("COMMENTS", default="")
    show_alias = XMLField("SHOWALIAS", "yesno", default=True)
    #: NOT `include_in_base`: Adder already has a method of that name, a cost
    #: concept hardcoded to False. Same word, different subject — which is why
    #: the XML name and the field name are declared separately.
    included_in_base = XMLField("INCLUDEINBASE", "yesno", default=False)
    private_mod = XMLField("PRIVATE", "yesno", default=False)
    source_option = XMLField("OPTION", default="", omit_if="")
    source_option_alias = XMLField("OPTION_ALIAS", default="", omit_if="")

    #: Rows remain where the storage is a private name __init__ owns.
    XML_ATTRS = (
        XMLAttr("QUANTITY", "_quantity", "int"),
        #: Modifier exposes `force_allow` as a property over this; binding the
        #: descriptor to the public name would have shadowed the property.
        XMLAttr("FORCEALLOW", "_force_allow", "yesno"),
        #: A sub-power of a CompoundPower is nested in the document and states
        #: its parent, but nothing linked it back: CompoundPower.powers holds
        #: the children while the children knew nothing of the compound, so
        #: both attributes vanished on write. Declared so the document's own
        #: values survive; the effective-parent logic in the serializer still
        #: overrides them when a real framework link exists.
        XMLAttr("PARENTID", "parent_id", "int"),
        XMLAttr("ULTRA_SLOT", "ultra", "yesno"),
        #: What a piece of equipment costs, weighs and whether it is being
        #: carried. Java reads all three unconditionally
        #: (GenericObject.java:3240) and writes them behind `isEquipment()`
        #: (:1929). Here nothing read them and the write was gated on
        #: `_is_equipment`, which the loader never sets — so the gate never
        #: opened and every equipped object came back stripped of all three.
        #: Declared instead of gated: the writer already states only what the
        #: document stated or the caller changed, which is the same answer the
        #: isEquipment gate was reaching for, without a flag to keep in sync.
        XMLAttr("PRICE", "price", "float"),
        XMLAttr("WEIGHT", "_weight", "float"),
        XMLAttr("CARRIED", "carried", "yesno"),
    )

    
    # Static ID counter
    _id_count = 0
    
    # ── Class registry ────────────────────────────────────────
    _registry: ClassVar[dict[str, type['GenericObject']]] = {}

    def __init_subclass__(cls, xmlid: str = None, **kwargs):
        super().__init_subclass__(**kwargs)
        if xmlid:
            cls._registry[xmlid] = cls
            cls.XMLID = xmlid

    # ID translations for backward compatibility
    _id_translations = {
        "RADIOTRANSMISSION": "RADIOPERCEIVETRANSMIT",
        "IRPERCEPTION": "INFRAREDPERCEPTION",
        "NRAY": "NRAYPERCEPTION",
        "UVPERCEPTION": "ULTRAVIOLETPERCEPTION",
        "HEARING": "HEARINGGROUP",
        "RADIO": "RADIOGROUP",
        "SIGHT": "SIGHTGROUP",
        "MENAL": "MENTALGROUP",
        "SMELL": "SMELLGROUP",
        "TOUCH": "TOUCHGROUP",
    }
    
    def __init__(self):
        """Initialize a new GenericObject."""
        GenericObject._id_count += 1
        self._id = GenericObject._id_count
        
        # Core identification
        self.xmlid: str = "GENERIC_OBJECT"
        self._name: str = ""
        self._display: str = ""
        self._alias: str = ""
        self.abbreviation: str = ""
        self.definition: str = ""
        self.notes: str = ""
        #: Sheet-display flags HD writes on every element. No field existed for
        #: the first two, so they were dropped on every write.
        #: HD writes PRIVATE on adders as well as modifiers; Modifier keeps
        #: its own, this gives adders somewhere to put it.
        #: OPTION/OPTION_ALIAS exactly as the document stated them. An object
        #: with a resolved `_selected_option` overwrites these on write; one
        #: without them kept nothing at all, losing the option on 29 elements.
        
        # Cost fields
        self._base_cost: float = 0.0
        self.orig_base_cost: float = 0.0
        self._base_cost_from_xml: bool = False
        self._level_value_from_xml: bool = False
        self._level_cost: float = 0.0
        self._level_value: float = 0.0
        self._levels: int = 0
        #: Java's field initialiser is 1; this port uses 0 and
        #: apply_adder_template keys on that (`if self.level_power == 0`), so
        #: changing it moves two oracle fixtures. The display reads it through
        #: `_level_power_for_display` instead, which restores Java's meaning
        #: without touching what the cost path relies on.
        self.level_power: int = 0
        self.level_multiplier: int = 1
        self._minimum_cost: float = 0.0
        self._max_cost: float = 0.0
        self.min_set: bool = False
        self.max_set: bool = False
        self.multiplier: float = 1.0
        self._minimum_level: int = 0
        self._max_level: int = 999999
        
        # Modifiers and adders
        self._assigned_modifiers: List['Modifier'] = []
        self._available_modifiers: List['Modifier'] = []
        self._assigned_adders: List['Adder'] = []
        self._available_adders: List['Adder'] = []
        #: xmlids of the adders this object's template offers, in the
        #: template's own order. Set by apply_template; empty for an
        #: object with no template entry.
        self._template_adder_order: List[str] = []
        self._options: List['Adder'] = []
        self._selected_option: Optional['Adder'] = None
        
        # Type and category
        self._types: List[str] = []
        self._is_power: bool = False  # Use underscore - accessed via is_power() method
        self._is_equipment: bool = False
        self.exclusive: bool = True
        
        # Display and behavior
        self.visible: bool = False
        self._uses_end: bool = False  # raw field; `uses_end` computes (Java usesEND())
        self._does_damage: bool = False  # Use underscore to avoid conflict with method
        #: The FIELDS behind doesBODY() / doesKnockback(). Java reads them
        #: through methods that the assigned modifiers can overrule; the
        #: properties below are those methods, and their setters write here, so
        #: every existing writer (the template loop, power constructors, the
        #: CustomPower XMLAttr) keeps working unchanged.
        self._does_body: bool = False
        self.killing: bool = False
        self._does_knockback: bool = False
        self.display_active_cost: bool = False
        
        # Range, target, duration. `range` is the template's word, whether the
        # power is ranged BY DEFAULT (HD getRange); the reach with modifiers
        # applied is `range_value` / `is_ranged`.
        self.range: str = ""
        self.target: str = "N/A"
        self._duration: str = ""
        self._defense: str = "NONE"
        
        # Parent relationship
        self._parent: Optional['HeroList'] = None
        self.parent_id: int = 0
        self.main_power: Optional['GenericObject'] = None
        
        # Other fields
        self.position: int = 0
        self.position_locked: bool = False
        #: HD writes FORCEALLOW on adders as well as modifiers; Modifier
        #: exposes it as a property over this same name.
        self._force_allow: bool = False
        self._quantity: int = 1
        self.price: float = 0.0
        self._weight: float = 0.0
        self.carried: bool = True
        self.ultra: bool = True
        self.fixed_value: bool = True
        self.allows_other_adders: bool = True
        self.allows_other_modifiers: bool = True
        self._included_in_template: bool = True
        self.include_notes_in_printout: bool = False
        self.show_build_dialog: bool = True
        self.show_option: bool = True
        self.stop_sign: bool = False
        self.warn_sign: bool = False
        self.dynamic_display: bool = False
        self.user_input: bool = False
        self.other_input_allowed: bool = False
        self.input: str = ""
        self.input_label: str = ""
        self.graphic: str = ""
        self.color: str = ""
        self.sfx: str = ""
        self.levels_lbl: str = ""
        self.option_lbl: str = ""
        self.text_output: str = ""
        
        # END cost related
        #: Java's field behind costsENDToMaintain() (GenericObject.java:3011).
        #: The METHOD is the property below; this is what it falls through to.
        self._costs_end_to_maintain: bool = True
        self._continuing_effect: bool = False
        self._use_end_reserve: bool = False
        
        # Sources
        self._sources: List[str] = []
        
        # Enhancer
        self.enhancer_applied: Optional['Enhancer'] = None
        
        # List modifier check flag
        self.list_mod_check: bool = False

    # ── Template application ─────────────────────────────────────

    def apply_template(self, tmpl: "TemplateData", option_id: str = None) -> None:
        """Apply template defaults to this object's cost attributes.

        *option_id* selects a specific option within the template (resolved
        via ``option_aliases`` first).  Option values take precedence over
        base template values; XML-supplied values (``_base_cost_from_xml``)
        take precedence over both.
        """
        from kirby_cost.template.dataclasses import OptionTemplate  # noqa: F811

        # Where the template says a modifier's option and input BELONG.
        #
        # HD reads SHOWOPTIONINPARENS / SHOWINPUTINPARENS / SHOWOPTIONONLY off
        # the element (Modifier.java:1002-1022) and they decide whether the
        # option is printed after the alias or inside the brackets. 32
        # modifiers in Main6E set the first and 3 set the second, and none of
        # them are ever stated by an HDC file — they are properties of the
        # modifier, not of the character. The fields existed here and stayed
        # False, so an AVAD printed
        # "Attack Versus Alternate Defense Very Common -> Rare Life Support
        # [appropriate Immunity]" instead of
        # "Attack Versus Alternate Defense (Life Support [...]; ...)".
        attrs = getattr(tmpl, "attributes", None) or {}
        for xml_name, field in (("SHOWOPTIONINPARENS", "show_option_in_parens"),
                                ("SHOWINPUTINPARENS", "show_input_in_parens"),
                                ("SHOWOPTIONONLY", "show_option_only")):
            if hasattr(self, field):
                stated = (attrs.get(xml_name) or "").strip().upper()
                if stated:
                    setattr(self, field, stated.startswith("Y"))

        # What the input MEANS, which only the template says. Damage Over Time
        # declares INPUTLABEL="can be negated by", and printing the input
        # without it leaves the sheet reading "damage occurs every 1 Day,
        # target's defenses only apply once" -- the opposite of the rule.
        # HDTParser has always read this; TemplateData carried no field for
        # it, so it stopped at the parser.
        stated_label = (attrs.get("INPUTLABEL") or "").strip()
        if stated_label and not (getattr(self, "input_label", "") or "").strip():
            self.input_label = stated_label

        # A sense usually may be moved to any group, and twelve in Main6E may
        # not — Nightvision belongs to Sight and nowhere else. HD prints the
        # group name only when there is a CHOICE of group
        # (`getAvailableGroups().size() > 1`), so leaving this at its default
        # of True made every such sense print a group HD does not:
        # "Nightvision (Sight Group)" for HD's "Nightvision".
        # ISLIMITATION, and failing that the shape of the option costs — see
        # Modifier.is_limitation, which is a decision rather than a field.
        if hasattr(self, "_is_limitation"):
            stated = (attrs.get("ISLIMITATION") or "").strip().upper()
            if stated:
                self.is_limitation_set = True
                self._is_limitation = stated.startswith("Y")
            opts = getattr(tmpl, "options", None) or {}
            self._template_option_costs = [
                (o.base_cost, o.level_cost) for o in opts.values()]

        # Whether the power is ALLOWED to use Standard Effect. 18 powers in
        # Main6E say so and the field defaulted to False, so
        # `useStandardEffect()` returned False for every one of them and the
        # "(standard effect: 9 points)" note never printed.
        # The "how much of X does a level buy" family — STRINCREASE,
        # BODYINCREASE, KBINCREASE, DCVINCREASE, PERINCREASE, MASSMULTIPLIER,
        # HEIGHTINCREASE and their *LEVELS partners. Every one of these fields
        # existed on the objects that need them and every one sat at its
        # constructor default, because nothing read them off the template.
        #
        # The effect is that the branch guarded by "did the character buy any
        # of this" is false everywhere: a Danger Sense read "11-" where HD
        # writes "13-", and a Shrinking printed "(6 levels)" instead of the
        # height, mass and PER penalty it actually confers. The attribute name
        # is the field name upper-cased with the underscores removed, which is
        # HD's own convention and not a coincidence worth hiding behind a
        # lookup table.
        for field, cast in (
            ("str_increase", float), ("str_increase_levels", int),
            ("pd_increase", float), ("pd_increase_levels", int),
            ("ed_increase", float), ("ed_increase_levels", int),
            ("body_increase", float), ("body_increase_levels", int),
            ("kb_increase", float), ("kb_increase_levels", int),
            ("stun_increase", float), ("stun_increase_levels", int),
            ("dcv_increase", float), ("dcv_increase_levels", int),
            ("per_increase", float), ("per_increase_levels", int),
            ("height_increase", float), ("height_increase_levels", int),
            ("width_increase", float), ("width_increase_levels", int),
            ("reach_increase", float), ("reach_increase_levels", int),
            ("mass_multiplier", float), ("mass_multiplier_levels", int),
        ):
            if not hasattr(self, field):
                continue
            stated = (attrs.get(field.upper().replace("_", "")) or "").strip()
            if stated:
                try:
                    setattr(self, field, cast(float(stated)))
                except ValueError:
                    pass

        # MULTIPLIER — whether the modifier's value is a MULTIPLIER rather
        # than a fraction. Three modifiers set it (ORGANIZATION, ONEDEFENSE,
        # LOCKOUT) and the field was never read, so an Organization Contact
        # worth 2 printed "(+2)" where HD writes "(x3)": the same number said
        # two entirely different ways.
        if hasattr(self, "is_multiplier"):
            stated = (attrs.get("MULTIPLIER") or "").strip().upper()
            if stated:
                self.is_multiplier = stated.startswith("Y")

        if hasattr(self, "standard_effect_allowed"):
            stated = (attrs.get("STANDARDEFFECTALLOWED") or "").strip().upper()
            if stated:
                self.standard_effect_allowed = stated.startswith("Y")

        if hasattr(self, "allow_any_group"):
            stated = (attrs.get("ALLOWANYGROUP") or "").strip().upper()
            if stated.startswith("N"):
                self.allow_any_group = False

        # What the template CALLS this object, as distinct from what this
        # character calls it. Focus is the one that shows: HD compares
        # `getAlias()` against `getDisplay()` and prints the alias inside the
        # brackets only when they DIFFER — a character who renamed the
        # limitation gets both names, one who did not gets one. The display
        # was never filled in from the template, so it was "" on every
        # modifier, the two never matched, and 954 foci printed
        # "OIF (Focus; demonic weapon; -1/2)" for HD's
        # "OIF (demonic weapon; -1/2)". DISPLAY is not serialised, so this
        # reaches the display layer and nothing else.
        if not (self._display or "").strip() and getattr(tmpl, "display", ""):
            self._display = tmpl.display

        # The ORDER of the template's adders, which the display layer needs
        # and the cost layer does not. HD walks this list rather than the
        # character's own, so the clauses print in the order the template
        # defines them regardless of the order they sit in the HDC file.
        if getattr(tmpl, "adders", None):
            self._template_adder_order = list(tmpl.adders.keys())

        option_set_lc = False
        option_set_lv = False
        option_set_lm = False

        # Resolve aliases
        if option_id and tmpl.option_aliases:
            if option_id not in tmpl.options:
                for pattern, target in tmpl.option_aliases.items():
                    if pattern == option_id:
                        option_id = target
                        break
                    if pattern.startswith("*") and option_id.endswith(pattern[1:]):
                        option_id = target
                        break
                else:
                    option_id = tmpl.option_aliases.get("*", option_id)

        # Option-specific overrides (most authoritative after XML).
        # Options always win over the base template, even when their value
        # matches the default (e.g. level_multiplier=1 overrides a base of 2).
        if option_id:
            opt = tmpl.options.get(option_id)
            if opt:
                if opt.level_cost != 0:
                    if opt.level_cost != -1.0:  # -1 = the option states no level pricing
                        self._level_cost = opt.level_cost
                    option_set_lc = True
                if opt.level_value != 0:
                    if opt.level_value != -1.0:
                        self._level_value = opt.level_value
                    option_set_lv = True
                self.level_power = opt.level_power
                self.level_multiplier = opt.level_multiplier
                option_set_lm = True
                # HD assigns the option's cost UNCONDITIONALLY for modifiers:
                # restoreFromSave reads the stated BASECOST (GenericObject.java
                # :3665) and then the OPTIONID restore (:3747) ends in
                # setSelectedOption() -> setBaseCost(option.getBaseCost()) --
                # mutation-proved 2026-08-30 (a lying AOE BASECOST=9.75 moved
                # HD's answer not at all). Powers keep the guarded rule the
                # corpus fought for (32 characters broke without it).
                from kirby_cost.objects.modifier import Modifier as _Modifier
                if isinstance(self, _Modifier):
                    self._base_cost = opt.base_cost
                elif opt.base_cost != 0 and self.orig_base_cost == 0:
                    self._base_cost = opt.base_cost

                # Record the option as an object, not just its numbers. Java
                # keeps the chosen OPTION as an Adder and reads it back through
                # getSelectedOption(); the port consumed the costs here and
                # dropped the option on the floor, leaving _selected_option
                # None for every template-driven choice. Roughly twenty display
                # methods dereference it — CombatLevels.column2_output raised
                # AttributeError on a plain CSL as a result — and three cost
                # paths read it too (Language's similarity floor, Skill's
                # automaton NOSTUN check, KnowledgeSkill's UAA check).
                if self._selected_option is None:
                    from kirby_cost.objects.adder import Adder as _Adder
                    chosen = _Adder()
                    chosen.xmlid = opt.xmlid
                    chosen._display = opt.display
                    chosen._alias = opt.alias or opt.display
                    # The DOCUMENT outranks the template here. HD writes
                    # OPTION_ALIAS from the option it held and restores it back
                    # onto the option on load, so what the file says IS the
                    # option's alias — including when it says nothing:
                    # `OPTION="3" OPTIONID="3" OPTION_ALIAS=""` on a custom
                    # LIMITEDPOWER means the option is not to be named, and HD's
                    # guard (`getAlias().trim().length() > 0`) then prints
                    # "Only With Grab (-1/2)". Reading the template instead
                    # printed the severity text HD uses to DERIVE the value:
                    # "Only With Grab Power loses about a third of its
                    # effectiveness". Presence, not truthiness — an empty
                    # OPTION_ALIAS is a statement, an absent one is not.
                    # A curated build doc states nothing as a source (see
                    # BuildNode.stated), so its alias counts when it is
                    # non-empty: that is how the builder writes STR Minimum's
                    # number (`option_alias`, AliasedPick).
                    if ("OPTION_ALIAS" in (getattr(self, "_source_attrs", None) or ())
                            or self.source_option_alias):
                        chosen._alias = self.source_option_alias or ""
                    chosen._base_cost = opt.base_cost
                    chosen._selected = True
                    chosen._display_in_string = opt.display_in_string
                    chosen._levels = opt.levels
                    # LEVEL VALUE too. Java reads it straight off the option
                    # -- `mod.getSelectedOption().getLevelValue()` is how
                    # Increased Endurance multiplies END (GenericObject.java:
                    # 1824-1830) -- and leaving it at the constructor's 0.0
                    # made a "2X" option multiply by nothing. Power Lad's STR
                    # slot reported 1 END where Hero Designer prints 8.
                    chosen._level_value = opt.level_value
                    chosen.parent = self
                    self._selected_option = chosen

        # Base template values — only when option didn't set them
        if not option_set_lc:
            if tmpl.level_cost != 0:
                self._level_cost = tmpl.level_cost
            elif tmpl.level_cost == 0 and tmpl.level_value in (0, -1, -1.0):
                self._level_cost = 0.0
                self._level_value = 0.0
        # The template wins when it states a level value, exactly as it does
        # for level_cost above. This used to apply only when the object's own
        # value was still 0.0, which silently let a class default beat the
        # template: PD initialises to 1.0, so Vehicle6E's LVLVAL="2" never took
        # and a vehicle's 13 PD cost 13 x 3 = 39 instead of 13/2 x 3 = 19.5.
        #
        # It was invisible while every character was costed against Main6E,
        # whose PD is LVLVAL="1" — the same as the class default. It surfaced
        # the moment characters began resolving their own templates. In Java
        # there is no merge to get wrong: the object IS the template's clone,
        # so the template's value is simply the object's.
        if (tmpl.level_value not in (0, -1, -1.0)
                and not option_set_lv
                and not self._level_value_from_xml):
            self._level_value = tmpl.level_value
        if self.level_power == 0 and tmpl.level_power not in (0, 1):
            self.level_power = tmpl.level_power
        if not option_set_lm and self.level_multiplier == 1 and tmpl.level_multiplier != 1:
            self.level_multiplier = tmpl.level_multiplier

        # HD falls back to the template's FIRST option when the document
        # names none: `if (selectedOption == null && options.size() > 0)
        # selectedOption = options.get(0)` (GenericObject.java:2724). Bokor
        # has an Entangle whose "Takes No Damage From Attacks" states a
        # BASECOST and no OPTION at all, and HD still prints "Takes No Damage
        # From Attacks Limited Group" -- the first option in the template.
        #
        # Only the OBJECT is built, never its costs. Java's fallback lives in
        # a lazy getter that returns an option and applies nothing; the costs
        # for an unstated option already came from the document's BASECOST.
        # Running the block above with a guessed option_id would apply the
        # first option's level_cost, level_value and multiplier as well, which
        # is a cost change made for a display reason.
        #
        # It has to be an object rather than an alias because the display
        # branches test for one, and a subclass may deliberately return None:
        # AlternateCombatValue nulls an option that does not match the kind of
        # power it sits on, and must keep printing nothing.
        if (self._selected_option is None and not option_id
                and getattr(tmpl, "options", None)):
            first = next(iter(tmpl.options.values()), None)
            if first is not None:
                from kirby_cost.objects.adder import Adder as _Adder
                default_opt = _Adder()
                default_opt.xmlid = first.xmlid
                default_opt._display = first.display
                default_opt._alias = first.alias or first.display
                default_opt._selected = True
                default_opt._display_in_string = first.display_in_string
                # The option carries its own price, exactly as the resolved
                # branch above copies it. HD's Template builds every option
                # Adder priced, and clone() re-prices a power from it
                # (GenericObject.clone -> setSelectedOption ->
                # SenseAffectingPower reads ad.getBaseCost()); an unpriced
                # default left ReducedEND judging a Shape Shift prototype
                # as costing no END.
                default_opt._base_cost = first.base_cost
                default_opt._levels = first.levels
                default_opt._level_value = first.level_value
                default_opt.parent = self
                self._selected_option = default_opt

        # Min/max — template is authoritative
        if tmpl.min_set:
            self._minimum_cost = tmpl.minimum_cost
            self.min_set = True
        else:
            self.min_set = False
            self._minimum_cost = 0.0
        if tmpl.max_set:
            self._max_cost = tmpl.max_cost
            self.max_set = True
        else:
            self.max_set = False

        # Sense rates — the template is the only source. A sense adder charges
        # all_cost / group_cost / sense_cost depending on what it was bought
        # for (see SenseAdder.selected_option), and only the element knows the
        # three numbers.
        for _rate in ("all_cost", "group_cost", "sense_cost"):
            _value = getattr(tmpl, _rate, -1.0)
            if _value != -1.0 and hasattr(self, _rate):
                setattr(self, _rate, _value)

        # Duration, target, uses_end.
        #
        # The XML wins, as it does for BASECOST and LVLVAL. Java builds the
        # object FROM the template and then restores the document onto it, so
        # a stated value is the last word; this loader runs the two the other
        # way round, and these three lines used to overwrite what `_init` had
        # just read. A custom power stating END="No" came back saying "Yes",
        # on 209 characters, and TARGET="N/A" came back "SELFONLY" — the
        # heuristics here ("only if empty", "only if N/A") were standing in for
        # the precedence, and could not tell a document that said "N/A" from
        # one that said nothing at all.
        #
        # Gated on the source having stated it AND this class declaring it:
        # `_source_attrs` is every attribute on the element, including ones no
        # subclass reads, and suppressing the template for an attribute that
        # was never loaded would leave the field at its constructor default.
        stated = self._stated_and_declared()
        # A campaign's rules outrank the document. Everything below is guarded
        # on "the source did not state this", which is right for a template
        # default and wrong for a house rule: a rule a character can be exempt
        # from is not a rule, so an attribute the campaign forced is removed
        # from the guard, per attribute -- forcing one does not free the
        # others. This does NOT cover the cost fields (base_cost,
        # minimum_cost, max_cost) even though the corpus states BASECOST 371
        # times: they are not gated by `stated` at all -- they are set through
        # min_set/max_set and _base_cost_from_xml. That was measured, and the
        # decision was to REFUSE those fields at `CampaignRules.set()` time
        # rather than build a second branch here; see `_UNSUPPORTED_FIELDS` in
        # kirby_cost/campaign/rules.py, which names each one and why. A GM who
        # wants to re-price a power uses level_cost, which IS wired.
        #
        # The XML name is usually the field name upper-cased with underscores
        # removed -- HD's own convention, used verbatim by the *_increase
        # family further down this method. It is NOT always that: `uses_end`
        # is gated on "END", not the derived "USESEND", so deriving it here
        # would subtract a name that was never in `stated` and the campaign's
        # rule would silently lose. Irregular names go in the override map.
        forced = getattr(tmpl, "campaign_forced", frozenset())
        forced_xml = {
            _XML_NAME_OVERRIDES.get(f, f.upper().replace("_", ""))
            for f in forced
        }
        if forced_xml:
            stated = stated - forced_xml

        # TYPES come from the TEMPLATE. An object's own element rarely states
        # them -- Main6E declares `<DETECT ...><TYPE>SPECIAL</TYPE>
        # <TYPE>SENSORY</TYPE>` and the .hdc says nothing -- so reading only
        # the document left every loaded object with an EMPTY type list.
        # HTMLWriter.filterByType (:212-227) branches on exactly this, which
        # is why an .hde export never printed `sensory_power: true`.
        # Appended, not assigned: a document that does state a type keeps it.
        for declared in tmpl.types or ():
            if declared and declared not in self._types:
                self._types.append(declared)

        # Each of these four carries a SECOND guard beyond `stated` -- on the
        # object's CURRENT value ("only if it has no duration", "only if
        # target is empty or N/A"), or, for uses_end, by only ever assigning
        # True. Those guards stand in for the same precedence `stated` does,
        # so removing a name from `stated` alone left the campaign losing
        # anyway: measured, forced defense=NORMAL over a document that stated
        # MENTAL came back MENTAL, forced target=SELFONLY over DCV came back
        # DCV, forced range=LOS over "No" came back "No", and a forced
        # uses_end=False could never be assigned at all. A forced field is
        # therefore assigned UNCONDITIONALLY; the heuristic guards remain for
        # the ordinary, uncampaigned path.
        if "END" in forced_xml:
            self.uses_end = tmpl.uses_end
        elif tmpl.uses_end and "END" not in stated:
            self.uses_end = True
        # CONTINUINGEFFECT is template-only (no HDC element ever states it);
        # Java's continuingEffect() is a plain field the template seeds
        # (GenericObject.java:3003-3005). Main6E states it on Telepathy,
        # Entangle, Barrier and 20 others.
        if "CONTINUINGEFFECT" in forced_xml:
            self._continuing_effect = bool(getattr(tmpl, "continuing_effect", False))
        elif getattr(tmpl, "continuing_effect", False):
            self._continuing_effect = True
        # HD builds every object FROM the template prototype (GenericObject.java
        # :3131-3133 reads DURATION off the template element) and only then
        # overlays what the document states (restoreFromSave). So the template
        # beats a class constructor's hardcoded duration; a stated DURATION
        # beats both. The old "only if the constructor left it empty" guard
        # let ForceWall/Telepathy/26 others keep CONSTANT where Main6E says
        # INSTANT or PERSISTENT -- the stateful matrix's 106 orig_duration cells.
        if tmpl.duration and "DURATION" not in stated:
            self._duration = tmpl.duration
        if "TARGET" in forced_xml:
            self.target = tmpl.target
        elif tmpl.target and "TARGET" not in stated:
            self.target = tmpl.target  # template beats the constructor, as DURATION above
        # DEFENSE, on the same terms as TARGET: the template states it, the
        # document rarely does, and the constructor's default is "NONE" --
        # which reads as an answer rather than as an absence.
        if "DEFENSE" in forced_xml:
            self.defense = tmpl.defense
        elif tmpl.defense and "DEFENSE" not in stated:
            self._defense = tmpl.defense  # template beats the constructor, as DURATION above
        # Combat facts stated by the template. These are what let a GM's house
        # rules reach the fight: kirby-cost reads the .hdt, so a campaign that
        # edits KILLING="No" on the killing attacks, or turns knockback off,
        # emits changed facts that kirby-combat consumes without knowing a rule
        # was changed. The tri-state is load-bearing -- see TemplateData.killing.
        # An HDC file that states the attribute itself still wins over both.
        for attribute, xml_name in (
            ("killing", "KILLING"),
            ("does_body", "DOESBODY"),
            ("does_damage", "DOESDAMAGE"),
            ("does_knockback", "DOESKNOCKBACK"),
        ):
            stated_value = getattr(tmpl, attribute, None)
            if stated_value is None or xml_name in stated:
                continue
            # A subclass may DERIVE the fact rather than store it -- Maneuver
            # computes does_damage from its own effect string and exposes it
            # read-only. That is an authority, not a gap: an object that works
            # the answer out from itself is not waiting to be told. Skip it.
            descriptor = getattr(type(self), attribute, None)
            if isinstance(descriptor, property) and descriptor.fset is None:
                continue
            setattr(self, attribute, stated_value)
        # RANGE is the word that decides whether a power reaches at all, and
        # only the template states it — an HDC file never does. Without it
        # every power read as un-ranged and range_value returned 0.
        if "RANGE" in forced_xml:
            self.range = tmpl.range
        elif getattr(tmpl, "range", "") and not (self.range or "").strip() \
                and "RANGE" not in stated:
            self.range = tmpl.range

        # Applicability, from the template. Types were previously supplied
        # only by a three-entry hand table in the loader (_MODIFIER_TYPES),
        # so type gating in included() was dead for every other modifier.
        if getattr(tmpl, "types", ()) and not getattr(self, "_types", None):
            self._types = list(tmpl.types)
        # MINVAL -> minimumLevel (GenericObject.java:3329-3335, template init).
        # Placed HERE because the modifier apply-path never reaches the
        # power-fields region above; only Modifier.levels clamps on it, so a
        # power carrying it is inert (sold-back characteristics keep negative
        # levels).
        if getattr(tmpl, "min_val", 0) and not self._minimum_level:
            self._minimum_level = int(tmpl.min_val)
        if hasattr(self, "_excludes"):
            self._excludes = tuple(getattr(tmpl, "excludes", ()))
            self._requires = tuple(getattr(tmpl, "requires", ()))
            self._requires_all = bool(getattr(tmpl, "requires_all", False))

    def _stated_and_declared(self) -> frozenset:
        """XML attribute names that outrank the template: what the source stated
        and this class also reads, and what a build doc's node decided
        (`BuildNode.decided`)."""
        stated = getattr(self, "_source_attrs", None) or frozenset()
        decided = getattr(self, "_decided_attrs", frozenset())
        if not stated and not decided:
            return frozenset()
        declared = {d.attr for d in type(self).xml_schema()}
        return frozenset((stated | decided) & declared)

    # ── Polymorphic methods (overridden in subclasses) ──────────
    # These remain as methods because subclasses override them.

    @property
    def base_cost(self) -> float:
        """Get the base cost. Override in subclasses for computed costs."""
        return self._base_cost

    @base_cost.setter
    def base_cost(self, cost: float) -> None:
        """Set the base cost, tracking original if first assignment."""
        self._base_cost = cost
        if self.orig_base_cost == 0.0:
            self.orig_base_cost = cost

    @property
    def levels(self) -> int:
        """Get the number of levels. Override in subclasses. (Java's
        getLevels() clamps at minimumLevel, GenericObject.java:1996-2001, but
        a generic clamp here floors sold-back characteristics -- the Zombie's
        Running is LEVELS=-6 and HD prices it that way -- so the clamp lives
        only where the oracle evidenced it: Modifier.levels.)"""
        return self._levels

    @levels.setter
    def levels(self, value: int) -> None:
        self._levels = value

    @property
    def level_cost(self) -> float:
        """Get the cost per level. Override in subclasses."""
        return self._level_cost

    @level_cost.setter
    def level_cost(self, value: float) -> None:
        self._level_cost = value

    @property
    def level_value(self) -> float:
        """Get the value per level. Override in subclasses."""
        return self._level_value

    @level_value.setter
    def level_value(self, value: float) -> None:
        self._level_value = value

    @property
    def minimum_level(self) -> int:
        """Get the minimum level. Override in subclasses."""
        return self._minimum_level

    @minimum_level.setter
    def minimum_level(self, value: int) -> None:
        self._minimum_level = value

    @property
    def minimum_cost(self) -> float:
        """Get the minimum cost. Override in subclasses."""
        return self._minimum_cost

    @minimum_cost.setter
    def minimum_cost(self, value: float) -> None:
        self._minimum_cost = value

    @property
    def max_cost(self) -> float:
        """Get the maximum cost. Override in subclasses."""
        return self._max_cost

    @max_cost.setter
    def max_cost(self, value: float) -> None:
        self._max_cost = value

    # --- Auto-generated properties for renamed attributes ---

    @property
    def alias(self) -> str:
        """Get the alias."""
        return self._alias

    @alias.setter
    def alias(self, value: str) -> None:
        self._alias = value

    @property
    def name(self) -> str:
        """Get the name."""
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        self._name = value

    @property
    def display(self) -> str:
        """``GenericObject.getDisplay`` (GenericObject.java:1631-1656).

        Substitutes a `[LVL]` placeholder with the level count, which a
        template uses to name a power after what was bought: Unluck is
        declared `DISPLAY="Unluck: [LVL]d6"` and prints as "Unluck: 1d6".
        Returning the raw field left the placeholder in the output.

        `level_power` raises rather than multiplies where a template says so,
        matching Java, and the count is thousand-separated as NumberFormat
        does.
        """
        display = self._display or ""
        marker = display.upper().find("[LVL]")
        if marker < 0:
            return display
        levels = self.levels
        if getattr(self, "_level_power", 1) != 1:
            levels = int(self._level_power ** self.levels)
        return f"{display[:marker]}{levels:,}{display[marker + 5:]}"

    @display.setter
    def display(self, value: str) -> None:
        self._display = value

    @property
    def duration(self) -> str:
        """The EFFECTIVE duration -- GenericObject.java:1673-1761.

        Java's ``getDuration()`` is not a field read: the duration Advantages
        and Limitations rewrite it, and in 6E a blank duration reports
        INSTANT. The engine returned the raw field, so every rule that
        branches on duration answered a different question from HD's.
        ``orig_duration`` (Java ``getOrigDuration()``, :1763) is the field.
        """
        duration = self._duration or ""
        all_mods = self._java_all_assigned_modifiers()

        def has(xmlid: str):
            return GenericObject.find_object_by_id(all_mods, xmlid)

        def has_own(xmlid: str):
            return GenericObject.find_object_by_id(self.assigned_modifiers, xmlid)

        if has("INSTANT") is not None:
            return "INSTANT"

        if is_6e():
            if duration in ("PERSISTENT", "INHERENT"):
                if has("NONPERSISTENT") is not None:
                    return "CONSTANT"
                # TODO(validation follow-up): Java computes usesEND()
                # (GenericObject.java:4295-4328); uses_end is a cost input
                # here, so a PERSISTENT power bought with Charges reports
                # CONSTANT where HD says PERSISTENT.
                if self.uses_end:
                    return duration if has_own("COSTSENDTOMAINTAIN") is not None else "CONSTANT"
                return duration
            if has("INHERENT") is not None:
                if self.uses_end:
                    return "INHERENT" if has_own("COSTSENDTOMAINTAIN") is not None else "CONSTANT"
                return "INHERENT"
            if has("PERSISTENT") is not None:
                if self.uses_end:
                    reduced = has("REDUCEDEND")
                    zero = (reduced is not None
                            and reduced.selected_option is not None
                            and reduced.selected_option.xmlid == "ZERO")
                    if has_own("COSTSENDTOMAINTAIN") is not None or zero:
                        return "PERSISTENT"
                    return "CONSTANT"
                return "PERSISTENT"
            if has("CONTINUOUS") is not None:
                return "CONSTANT"
            if duration == "CONSTANT":
                return "CONSTANT"
            return "INSTANT"

        # 5E (GenericObject.java:1737-1760)
        if (has("NONPERSISTENT") is not None
                or (duration in ("PERSISTENT", "INHERENT") and self.uses_end)):
            return "CONSTANT"
        if has("INHERENT") is not None:
            return "INHERENT"
        if has("PERSISTENT") is not None:
            return "PERSISTENT"
        if has("CONTINUOUS") is not None:
            return "CONSTANT"
        return duration.strip().upper()

    @duration.setter
    def duration(self, value: str) -> None:
        self._duration = value

    def costs_end_to_maintain(self) -> bool:
        """GenericObject.costsENDToMaintain (GenericObject.java:3011-3036).

        A METHOD in Java, and the engine had only the field, so the one caller
        (Persistent.included) called a bool and raised TypeError.
        """
        mods = self.assigned_modifiers
        if GenericObject.find_object_by_id(mods, "COSTSENDTOMAINTAIN") is not None:
            return True
        if self.duration != "INSTANT":
            costs_end = GenericObject.find_object_by_id(mods, "COSTSEND")
            if costs_end is not None:
                option = costs_end.selected_option
                if option is not None and option.xmlid == "ACTIVATE":
                    return False
            if GenericObject.find_object_by_id(mods, "COSTSENDONLYTOACTIVATE") is not None:
                return False
            if self.end_usage <= 0:
                return False
            return self._costs_end_to_maintain
        return False

    @property
    def does_body(self) -> bool:
        """GenericObject.doesBODY (GenericObject.java:868-895).

        The field, unless an assigned modifier overrules it: AVAD, NND, AVLD,
        Based On ECV and STUN Only all turn it off, and the Does BODY Advantage
        turns it back on. ``orig_does_body`` is the field.
        """
        ret = self._does_body
        all_mods = self._java_all_assigned_modifiers()

        def has(xmlid: str):
            return GenericObject.find_object_by_id(all_mods, xmlid) is not None

        if ret:
            for off in ("AVAD", "NND", "AVLD", "BOECV", "STUNONLY"):
                if has(off):
                    ret = False
        if not ret and has("DOESBODY"):
            ret = True
        return ret

    @does_body.setter
    def does_body(self, value: bool) -> None:
        self._does_body = value

    @property
    def orig_does_body(self) -> bool:
        """The DOESBODY field, before the modifiers overrule it."""
        return self._does_body

    @orig_does_body.setter
    def orig_does_body(self, value: bool) -> None:
        # Same storage as the does_body setter -- named separately so a
        # caller that means "the field HD writes back out" (CustomPower's
        # exporter) can say so, distinct from does_body's meaning
        # ("what an object of this class currently reports").
        self._does_body = value

    @property
    def does_knockback(self) -> bool:
        """GenericObject.doesKnockback (GenericObject.java:914-942).

        The field, unless an assigned modifier overrules it: STUN Only, NND,
        AVLD and Based On ECV turn it off; Does BODY and Does Knockback turn it
        on; No Knockback turns it off last. Note the order -- Java re-checks
        NOKB after the two turn-ons, so NOKB wins over DOESKB.
        ``orig_does_knockback`` is the field.
        """
        ret = self._does_knockback
        all_mods = self._java_all_assigned_modifiers()

        def has(xmlid: str):
            return GenericObject.find_object_by_id(all_mods, xmlid) is not None

        for off in ("STUNONLY", "NND", "AVLD", "BOECV"):
            if has(off):
                ret = False
        if has("DOESBODY"):
            ret = True
        if not ret and has("DOESKB"):
            ret = True
        if ret and has("NOKB"):
            ret = False
        return ret

    @does_knockback.setter
    def does_knockback(self, value: bool) -> None:
        self._does_knockback = value

    @property
    def orig_does_knockback(self) -> bool:
        """The DOESKNOCKBACK field, before the modifiers overrule it."""
        return self._does_knockback

    @orig_does_knockback.setter
    def orig_does_knockback(self, value: bool) -> None:
        self._does_knockback = value

    @property
    def orig_duration(self) -> str:
        """The duration FIELD, before the duration modifiers rewrite it --
        Java getOrigDuration(), GenericObject.java:1763-1765."""
        return self._duration

    @orig_duration.setter
    def orig_duration(self, value: str) -> None:
        self._duration = value

    @property
    def defense(self) -> str:
        """Java's computed getDefense() (GenericObject.java:1542-1567), not
        the raw field: BASEDONCON forces NORMAL, BOECV its option (STANDARD
        NORMAL, else MENTAL), UOO POWER, NND and AVLD SPECIAL -- read over the
        object's own modifiers plus its parent List's, as the Java does."""
        return self.defense_ignoring("")

    def defense_ignoring(self, ignore_id: str) -> str:
        """getDefense(String ignoreID) (GenericObject.java:1578-1620): the
        same computation with one modifier xmlid left out -- AVLD prices
        itself against the defense the power would have without AVLD."""
        ret = self._defense
        mods = self.all_assigned_modifiers

        def has(xmlid):
            return xmlid != ignore_id and GenericObject.find_object_by_id(mods, xmlid) is not None

        if has("BASEDONCON"):
            ret = "NORMAL"
        if has("BOECV"):
            mod = GenericObject.find_object_by_id(mods, "BOECV")
            opt = getattr(mod, "selected_option", None)
            opt_id = (getattr(opt, "xmlid", "") or getattr(mod, "option_id", "") or "").upper()
            ret = "NORMAL" if opt_id == "STANDARD" else "MENTAL"
        if has("UOO"):
            ret = "POWER"
        if has("NND"):
            ret = "SPECIAL"
        if has("AVLD"):
            ret = "SPECIAL"
        return ret

    @defense.setter
    def defense(self, value: str) -> None:
        self._defense = value

    @property
    def orig_defense(self) -> str:
        """The raw field -- what the template/document stated."""
        return self._defense

    @orig_defense.setter
    def orig_defense(self, value: str) -> None:
        self._defense = value

    @property
    def available_modifiers(self) -> List['Modifier']:
        """Get the available modifiers."""
        return self._available_modifiers

    @available_modifiers.setter
    def available_modifiers(self, value: List['Modifier']) -> None:
        self._available_modifiers = value

    @property
    def parent(self) -> Optional['HeroList']:
        """Get the parent."""
        return self._parent

    @parent.setter
    def parent(self, value: Optional['HeroList']) -> None:
        self._parent = value

    @property
    def quantity(self) -> int:
        """Get the quantity."""
        return self._quantity

    @quantity.setter
    def quantity(self, value: int) -> None:
        self._quantity = value

    @property
    def weight(self) -> float:
        """Get the weight."""
        return self._weight

    @weight.setter
    def weight(self, value: float) -> None:
        self._weight = value

    @property
    def max_level(self) -> int:
        """Get the maximum level."""
        return self._max_level

    @max_level.setter
    def max_level(self, value: int) -> None:
        self._max_level = value

    @property
    def sources(self) -> List[str]:
        """Get the sources."""
        return self._sources

    @property
    def use_end_reserve(self) -> bool:
        """Get whether END reserve is used."""
        return self._use_end_reserve

    @property
    def equipment(self) -> bool:
        """Get whether this is equipment."""
        return self._is_equipment

    @equipment.setter
    def equipment(self, value: bool) -> None:
        self._is_equipment = value

    @property
    def included_in_template(self) -> bool:
        """Get whether included in template."""
        return self._included_in_template

    @property
    def id(self) -> int:
        """The object's identity — assigned once, never reassigned.

        Consumers index on this: it is the only thing about an object that is
        genuinely its own. The xmlid is a TYPE ("this is an Energy Blast") and
        the name is a display string, and a character may legitimately carry
        several powers agreeing on both — so any key built from them collides,
        silently.

        Set at construction (from the source's `ID` when it supplies one,
        otherwise from the process counter) and read-only thereafter. An
        identity a caller can overwrite is not an identity: a stale handle
        would quietly start resolving to a different object instead of
        failing loudly.
        """
        return self._id

    @property
    def base_cost_from_xml(self) -> bool:
        """Get whether base cost was from XML."""
        return self._base_cost_from_xml

    @property
    def range_value(self) -> int:
        """How far the power reaches, in metres. -1 is Line Of Sight.

        Ported from ``GenericObject.getRangeValue``. RANGE is a WORD in the
        template — "Yes", "Self", "LOS", "No" — not a number, and this parsed
        it with `int(float(self.range))`, which throws for every one of them
        and returned 0. A ranged power therefore had no range at all, which is
        why a Clairsentience printed "x2 Range (0m)".

        A ranged power's reach is derived from its COST: ten metres per point
        of total cost in 6E (five per Active Point in 5E), before the adders
        that are not included in the base. Several modifiers cut it short —
        No Range and Damage Shield to nothing, Line Of Sight and Based On ECV
        to unlimited.
        """
        from kirby_cost.util.rounder import round_half_down, round_half_up
        word = (self.range or "No").strip().upper()
        mods = self.all_assigned_modifiers

        def has(xmlid):
            return GenericObject.find_object_by_id(mods, xmlid) is not None

        def cost_metres(round_fn):
            # 6E: ten metres per point of TOTAL cost, before the adders that
            # are not included in the base; 5E: five per Active Point.
            if is_6e():
                tot = self.total_cost
                for ad in self.assigned_adders:
                    if not ad.include_in_base() and not ad.custom:
                        tot -= ad.total_cost
                return int(round_fn(tot * 10))
            return int(round_fn(self.active_cost * 5))

        def increased_max_range():
            """The recursive dance at GenericObject.java:2365-2382 (and its two
            twins): remove INCREASEDMAXRANGE from the OWN list, re-derive the
            range without it, restore, multiply by power^(levels*level_value),
            round half DOWN. Returns None when the branch does not fire."""
            inc = GenericObject.find_object_by_id(self.assigned_modifiers,
                                                  "INCREASEDMAXRANGE")
            if inc is None or inc.levels <= 0:
                return None
            value = float(inc.level_power) ** (inc.levels * inc.level_value)
            if value <= 0:
                return None
            own = self.assigned_modifiers
            own.remove(inc)
            try:
                real = self.range_value
            finally:
                own.append(inc)
            return int(round_half_down(value * real))

        def uoo_uaa():
            mod = GenericObject.find_object_by_id(mods, "UOO")
            if mod is None:
                return None
            opt = getattr(mod, "selected_option", None)
            opt_id = (getattr(opt, "xmlid", "") or getattr(mod, "option_id", "") or "").upper()
            return mod, opt_id == "UAA"

        ranged = word == "YES" or has("BASEDONCON")
        if ranged and (not has("MOBILE") or is_6e()):
            # GenericObject.java:2346-2415
            if has("NORANGE") or has("DAMAGESHIELD"):
                return 0
            if has("BOECV") and not has("NORMALRANGE"):
                return -1
            imr = increased_max_range()
            if imr is not None:
                return imr
            if has("LOS"):
                return -1
            ret = cost_metres(round_half_up)
            uoo = uoo_uaa()
            if uoo is not None:
                _, uaa = uoo
                if uaa:
                    if has("LOS"):
                        return -1
                    if has("RANGED"):
                        return ret
                    return 0
                return ret
            return ret
        if word == "LOS" and not has("BASEDONCON") and (not has("MOBILE") or is_6e()):
            # GenericObject.java:2419-2472: a Line Of Sight power.
            if has("DAMAGESHIELD"):
                return 0
            if has("NORMALRANGE"):
                imr = increased_max_range()
                if imr is not None:
                    return imr
                return cost_metres(round_half_up if is_6e() else round_half_down)
            if has("SKINCONTACTREQUIRED"):
                return 0
            uoo = uoo_uaa()
            if uoo is not None:
                _, uaa = uoo
                if uaa:
                    if has("LOS"):
                        return -1
                    if has("RANGED"):
                        return cost_metres(round_half_down)
                    return 0
                return -1
            return -1
        # GenericObject.java:2474-2545: any other RANGE word (No, Self, HTH...)
        # -- the RANGED (or Ranged Recombination) modifier makes it ranged.
        if has("RANGED") or has("RANGEDRECOMBINATION"):
            if has("BOECV") or has("LOS"):
                return -1
            imr = increased_max_range()
            if imr is not None:
                return imr
            return cost_metres(round_half_down)
        return 0

    @property
    def is_ranged(self) -> bool:
        """Whether the power reaches past touch, its modifiers applied.

        HD's own test, `getRangeValue() != 0` (Ranged.java:127, which refuses
        Ranged on a power "already Ranged"; HTMLWriter.java:4269). Line Of
        Sight (-1) reaches. Ask THIS, not `range`: `range` is the template's
        word for whether the power is ranged by DEFAULT (HD `getRange`), so a
        No Range power bought with Ranged (+1/2) still says "No" there.
        6E1 p.130: Ranged (+1/2) gives a No Range power Standard Range; Aid
        (6E1 p.167) and Healing (6E1 p.232) are such powers.
        """
        return self.range_value != 0

    @property
    def document_xmlid(self) -> str:
        """The XMLID the DOCUMENT stated, which is not always `xmlid`.

        HD's `getXMLID()` returns whatever the file said. This engine
        overrides `xmlid` on the framework classes -- a Multipower reports
        "MULTIPOWER" -- because dispatch and serialisation key on it, but the
        file itself says `<MULTIPOWER XMLID="GENERIC_OBJECT">` and an exporter
        reproducing HD must print GENERIC_OBJECT.

        The value is already kept for round-trip (`_source_xmlid`, written
        back by serialize.py:219); this only gives it a name consumers may
        use.
        """
        return getattr(self, "_source_xmlid", "") or self.xmlid or ""

    @property
    def column3_output(self) -> str:
        """The purchase list's third column -- END usage when there is any.

        ``GenericObject.getColumn3Output`` (GenericObject.java:1526). Empty,
        not "0", when the object costs no END. `Power` overrides this with a
        three-way rule and `List` with a blank; both matter to the .hde
        export, which had no base to inherit from at all before this.
        """
        usage = self.end_usage
        return str(usage) if usage > 0 else ""

    @property
    def end_usage(self) -> int:
        """Get the END usage (cost per use)."""
        if hasattr(self, 'end'):
            return int(self.end)
        return 0
    
    @property
    def uses_end(self) -> bool:
        """Java's computed usesEND() (GenericObject.java:4295-4328), not the
        raw field: CHARGES forces False, COSTSEND forces True, REDUCEDEND
        follows its option (HALFEND keeps END, otherwise none). Reads the
        object's own modifiers plus its parent List's (via the main power for
        a compound constituent), as the Java does. The `apperend` override in
        the Java is a UI field this engine does not carry."""
        ret = self._uses_end
        mods = list(self.assigned_modifiers)
        parent = self.parent
        main = getattr(self, "main_power", None)
        if main is not None:
            parent = main.parent
        if parent is not None:
            mods = mods + list(parent.assigned_modifiers)
        if GenericObject.find_object_by_id(mods, "CHARGES") is not None:
            ret = False
        if GenericObject.find_object_by_id(mods, "COSTSEND") is not None:
            ret = True
        red = GenericObject.find_object_by_id(mods, "REDUCEDEND")
        if red is not None:
            opt = getattr(red, "selected_option", None)
            opt_id = (getattr(opt, "xmlid", "") or getattr(red, "option_id", "") or "").upper()
            ret = opt_id == "HALFEND"
        return ret

    @uses_end.setter
    def uses_end(self, value: bool) -> None:
        self._uses_end = bool(value)

    @property
    def orig_uses_end(self) -> bool:
        """The raw field -- what the template/document stated, before the
        modifier-aware computation. The exporter writes THIS (CustomPower.java
        saves the field, not usesEND())."""
        return self._uses_end

    @orig_uses_end.setter
    def orig_uses_end(self, value: bool) -> None:
        self._uses_end = bool(value)

    @property
    def continuing_effect(self) -> bool:
        """A plain field, as Java's continuingEffect() is (GenericObject.java
        :3003-3005): seeded from the template's CONTINUINGEFFECT by
        apply_template, never inferred. The old inference from duration
        modifiers made CostsENDToMaintain.java:68 unobservable and said True
        where HD says False for every CONTINUOUS power whose template states
        nothing."""
        return self._continuing_effect

    @continuing_effect.setter
    def continuing_effect(self, value: bool) -> None:
        self._continuing_effect = value
    
    @staticmethod
    def find_object_by_id(objects: List['GenericObject'], xmlid: str) -> Optional['GenericObject']:
        """Find an object by XML ID in a list. Recursively searches Lists and CompoundPowers."""
        if not objects:
            return None
        xmlid_upper = xmlid.strip().upper()
        for obj in objects:
            if hasattr(obj, 'objects'):
                found = GenericObject.find_object_by_id(obj.objects, xmlid)
                if found:
                    return found
            if obj.xmlid == "COMPOUNDPOWER" and hasattr(obj, 'powers'):
                found = GenericObject.find_object_by_id(obj.powers, xmlid)
                if found:
                    return found
            if obj.xmlid.upper() == xmlid_upper:
                return obj
        return None

    def _java_all_assigned_modifiers(self) -> List['Modifier']:
        """Java GenericObject.getAllAssignedModifiers (GenericObject.java:1323).

        Own modifiers + the parent list's, deduped by XMLID, with NO
        filtering.  (The engine's ``all_assigned_modifiers`` property applies
        VPP/CHARGES/LINKED filters consolidated from Java call sites — this
        helper is the literal Java combine used by getTarget().)
        """
        mods = list(self.assigned_modifiers)
        parent = self.parent
        if self.main_power is not None:
            parent = self.main_power.parent
        if parent is not None:
            for mod in parent.assigned_modifiers:
                if GenericObject.find_object_by_id(mods, mod.xmlid) is None:
                    mods.append(mod)
        return mods

    # ------------------------------------------------------------------
    # HD's third validation surface: verifyModifiers()
    # ------------------------------------------------------------------
    def hdc_id(self) -> str:
        """The HDC ``ID`` attribute this object was loaded with, as a string.

        The ONE accessor for the ID as an identity string (controller
        ruling): ``validation.verify`` and ``tests.matrix_support.hdc_id``
        both come through here rather than reading the loader's ``_id``
        stash. (Engine internals that compare raw numeric ids to each other
        -- ``List``'s dedupe, ``LINKED``'s target search -- still use the
        field directly; this is about naming an object, not comparing two.)
        """
        return str(self._id)

    @staticmethod
    def _allows_other_modifiers(obj) -> bool:
        """``allows_other_modifiers`` is a bool ATTRIBUTE on this class
        (base.py:239) but a METHOD override on the martial-arts elements and
        ``Disadvantage`` -- call it if callable, else read it. (Java has one
        ``allowsOtherModifiers()`` method; the port split it.)"""
        val = obj.allows_other_modifiers
        return val() if callable(val) else val

    def _verify_slot(self, slot, list_mods, findings) -> None:
        """One slot's turn of the List walk (GenericObject.java:4468-4560,
        and the identical constituent body at :4374-4460).

        HD adds EVERY common modifier the slot does not already carry, then
        walks them last-to-first: removes just that one, asks it about the
        DETACHED slot with ``listModCheck`` set, and puts it back before the
        next. Asking with the siblings present is deliberate -- that is the
        configuration the slot would really be in. Nothing is left changed:
        the slot's own list object, its parent and ``list_mod_check`` are
        restored in ``finally``, even if an ``included()`` raises.

        HD rule, no page (6E1 p.401's framework rules say a Multipower's
        common modifiers apply to every slot; the legality check itself is
        HD's, not the book's).
        """
        orig_list = slot.assigned_modifiers
        orig = list(orig_list)
        orig_parent = slot.parent
        orig_check = slot.list_mod_check
        missing = [m for m in list_mods
                   if GenericObject.find_object_by_id(orig, m.xmlid) is None]
        working = orig + missing
        try:
            slot.assigned_modifiers = list(working)
            slot.parent = None                      # :4479 / :4377 -- detached while asking
            for j in range(len(missing) - 1, -1, -1):   # :4482 last-to-first
                mod = missing[j]
                working.remove(mod)
                slot.assigned_modifiers = list(working)
                # NOTE (:4485) the Java also removes the modifier from the
                # LIST's own assigned list here. With the slot detached no
                # included() can reach the List, so it changes no verdict;
                # omitted so this method leaves the List untouched.
                if not GenericObject._allows_other_modifiers(slot):
                    # :4491-4497 -- the refusal IS the verdict; the rest of
                    # HD's dialog text is not ported.
                    reason = (f"{slot.alias} does not allow modifiers with "
                              f"its current configuration.")
                else:
                    slot.list_mod_check = True      # :4508-4510, around the ask only
                    reason = mod.included(slot) or ""
                    slot.list_mod_check = orig_check
                if reason.strip():
                    findings.append((mod, slot, reason))
                working.insert(j, mod)
                slot.assigned_modifiers = list(working)
        finally:
            slot.list_mod_check = orig_check
            slot.assigned_modifiers = orig_list     # the SAME list object back
            orig_list[:] = orig
            slot.parent = orig_parent

    def verify_modifiers(self) -> List[tuple]:
        """Everything HD's ``verifyModifiers()`` would complain about here.

        Ported from ``GenericObject.verifyModifiers`` (GenericObject.java:
        4338-4630) with the dialogs and the "remove the illegal modifier"
        preference taken out: each complaint becomes one
        ``(modifier, slot_or_None, reason)`` tuple instead of a JOptionPane,
        and ``[]`` is HD's ``true``. Nothing is mutated -- every list, parent
        and ``list_mod_check`` this walk touches is restored, including when
        an ``included()`` raises.

        Three branches, in the Java's order:

        * :4340-4348 a CompoundPower verifies its constituents first, and
          HD returns immediately if one of them fails.
        * :4363-4560 a List with slots checks each COMMON modifier against
          each slot (``_verify_slot``), plus :4551-4560's re-ask of every
          common modifier against the List itself when a slot is a Maneuver.
        * :4565-4630 anything else re-asks its OWN assigned modifiers.

        HD rule, no page.
        """
        from kirby_cost.objects.list import List as HeroList
        from kirby_cost.objects.disads.disadvantage import Disadvantage
        from kirby_cost.objects.powers.compound_power import CompoundPower
        from kirby_cost.objects.powers.naked_modifier import NakedModifier
        from kirby_cost.objects.martial_arts.maneuver import Maneuver
        from kirby_cost.objects.characteristics.characteristic import Characteristic

        findings: List[tuple] = []

        # :4340-4348 -- a CompoundPower verifies its constituents first and
        # HD bails out on the first one that fails.
        if isinstance(self, CompoundPower):
            for child in self.powers:
                child_findings = child.verify_modifiers()
                if child_findings:
                    return child_findings

        # :4352-4356 -- Disadvantages are never checked.
        if isinstance(self, Disadvantage):
            return findings

        assigned_list = self.assigned_modifiers
        assigned = list(assigned_list)

        # :4363-4560 -- the List walk.
        if isinstance(self, HeroList) and self.objects:
            maneuvers_involved = False
            for slot in self.objects:
                if isinstance(slot, Maneuver):
                    maneuvers_involved = True       # :4366-4368
                if isinstance(slot, CompoundPower):
                    # :4370-4468 -- HD detaches the CompoundPower, then runs
                    # the identical body against each CONSTITUENT (its loop
                    # variable is reassigned), not against the compound.
                    cp_parent = slot.parent
                    try:
                        slot.parent = None          # :4376
                        for constituent in slot.powers:
                            self._verify_slot(constituent, assigned, findings)
                    finally:
                        slot.parent = cp_parent     # :4467 (HD reattaches to the List)
                    continue
                self._verify_slot(slot, assigned, findings)
            # :4551-4560 -- with a Maneuver in the framework, every common
            # modifier is asked about the List itself. HD guards this with
            # `allOK`, which only goes false under the remove-illegal-mods
            # preference; a report-only walk never sets it, so this always
            # runs.
            if maneuvers_involved:
                for mod in assigned:
                    reason = mod.included(self) or ""
                    if reason.strip():
                        findings.append((mod, None, reason))
            return findings

        # :4565-4630 -- the plain-object loop, last-to-first.
        try:
            for i in range(len(assigned) - 1, -1, -1):
                mod = assigned[i]
                # :4567-4571 -- a NakedModifier's public advantages are the
                # point of the power; only private ones and limitations are
                # re-checked.
                if not mod.private and not mod.is_limitation and isinstance(self, NakedModifier):
                    continue
                working = assigned[:i] + assigned[i + 1:]   # :4572 remove before asking
                self.assigned_modifiers = working
                if not GenericObject._allows_other_modifiers(self):
                    reason = (f"{self.alias} does not allow modifiers with "
                              f"its current configuration.")           # :4575-4583
                else:
                    reason = mod.included(self) or ""                  # :4599
                    if isinstance(self, Characteristic) and self.add_modifiers_to_base:
                        # :4600-4614 -- HD asks a CLONE carrying the hero's
                        # actual characteristic value folded into levels, so
                        # a level-reading modifier sees the real total.
                        from kirby_cost.core.context import EngineContext
                        hero = EngineContext.active_hero()
                        clone = copy.copy(self)
                        for c in (getattr(hero, "characteristics", None) or []):
                            if c.xmlid == clone.xmlid:
                                clone.levels = clone.levels + int(c.characteristic_value())
                                break
                        reason = mod.included(clone) or ""
                if reason.strip():
                    findings.append((mod, None, reason))
        finally:
            self.assigned_modifiers = assigned_list
        return findings

    def effective_target(self) -> str:
        """Java GenericObject.getTarget (GenericObject.java:2805).

        The raw ``target`` attribute adjusted for assigned modifiers
        (own + parent list): BASEDONCON/UOO -> DCV, BOECV -> ECV,
        AOE/EXPLOSION -> HEX, SELFONLY -> SELFONLY (except MentalIllusions).
        Drives e.g. the Autofire +1 surcharge for non-DCV-targeted attacks.
        """
        ret = self.target
        all_mods = self._java_all_assigned_modifiers()
        if GenericObject.find_object_by_id(all_mods, "BASEDONCON") is not None:
            ret = "DCV"
        if GenericObject.find_object_by_id(all_mods, "UOO") is not None:
            ret = "DCV"
        if GenericObject.find_object_by_id(all_mods, "BOECV") is not None:
            ret = "ECV"
        if GenericObject.find_object_by_id(all_mods, "AOE") is not None:
            ret = "HEX"
        if GenericObject.find_object_by_id(all_mods, "EXPLOSION") is not None:
            ret = "HEX"
        if GenericObject.find_object_by_id(all_mods, "SELFONLY") is not None:
            from kirby_cost.objects.powers.mental_illusions import MentalIllusions
            if not isinstance(self, MentalIllusions):
                ret = "SELFONLY"
        return ret

    def __str__(self) -> str:
        return self._display if self._display else self._name if self._name else self.xmlid

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(xmlid={self.xmlid}, id={self._id})>"

    @property
    def sorting_value(self) -> str:
        """Java ``GenericObject.getSortingValue()`` (line 2737): ``toString()``.

        The port kept only ``Sense``'s override and dropped the base, so every
        caller that sorted a mixed adder list — ``Sense.adder_string`` above
        all — raised AttributeError the moment an adder was not a Sense.
        SenseAdder extends Power, not Sense, which is exactly that case.
        """
        return str(self)

    @property
    def alias_for_vector(self) -> str:
        """One object's contribution to an adder string.

        Java spells this as ``Adder.addAliasToVector(vec)`` (Adder.java:561),
        which appends to a caller-owned list and recurses; a property that
        returns this object's own text composes better in Python, and
        ``adder_string`` below does the recursion.
        """
        # Java concatenates rather than joining a list, and it trims ONLY the
        # alias (Adder.java:563-579). The option alias and the input go on
        # verbatim, so a document that wrote OPTION_ALIAS=" Harridan venom"
        # keeps its leading space and HD prints "Immunity:  Harridan venom"
        # with two. Stripping every part collapsed that to one.
        # `if (showAlias)` — Java gates the alias here as well as in
        # Adder.getColumn2Output. An adder whose name adds nothing to its
        # option turns it off: a Fringe Benefit's RELIGIOUSRANK is
        # SHOWALIAS="No" because "Religious Rank Priest" says the same thing
        # as "Priest" and says it worse.
        ret = (self.alias or "").strip() if getattr(self, "show_alias", True) else ""
        # The option's alias, from the resolved object where there is one and
        # from the document otherwise. This loader does not resolve option
        # objects for adders, so `_selected_option` is None on all of them and
        # this clause never fired — HD prints "Limitation Impairs Greatly
        # Impairing" where this printed "Limitation Impairs", on 2,686 adder
        # strings. OPTION_ALIAS is what HD wrote out FROM the option it had, so
        # the document carries the same string by a shorter route.
        option = self._selected_option
        option_alias = ""
        if option is not None:
            option_alias = option.alias or ""
        if not option_alias.strip():
            option_alias = getattr(self, "source_option_alias", "") or ""
        if option_alias.strip():
            if ret.strip():
                ret += " "
            ret += option_alias
        if self.input and self.input.strip():
            if ret.strip():
                ret += " "
            ret += self.input
        # Java joins the level suffix with ":  ", not a space
        # (Adder.addAliasToVector) — "Armor Piercing:  +2", not
        # "Armor Piercing +2". A multiplier-style adder shows the product
        # rather than the count.
        if self._levels > 0 and "[LVL]" not in (self._display or ""):
            power = self._level_power_for_display
            if power != 1:
                total = self.level_multiplier * (power ** self._levels)
                lvl = f"x{int(total)}"
            else:
                lvl = f"+{self._levels * self.level_multiplier}"
            ret += f":  {lvl}"
        return ret

    @property
    def _level_power_for_display(self) -> int:
        """Java's ``levelPower``, whose field initialiser is 1.

        This port initialises it to 0 and `apply_adder_template` keys on that
        to decide whether the template's value has been applied yet. The two
        meanings collide in the display: at 0 the "exponential adder" test
        (`levelPower != 1`) is true for EVERY adder, and the multiplier branch
        then computes multiplier x 0**levels, so "Telescopic:  +6" printed as
        "Telescopic:  x0". Reading 0 as Java's 1 here separates them.
        """
        return self.level_power or 1

    def add_alias_to_vector(self, vec: list) -> None:
        """Java ``Adder.addAliasToVector`` — append this object's contribution
        and then recurse into its children.

        The recursion is the point. A group adder is usually NOT selected —
        it is a heading, not a purchase — so it contributes nothing itself and
        the leaves under it contribute everything. A Weapon Element that
        printed "Common Melee Weapons" was naming the heading and dropping the
        weapons: HD writes "Blades, Staffs".

        ``alias_for_vector`` is the same text as a property, for callers that
        want one object's own contribution; this is the list-building form,
        which is what the classes that sort their adders need.
        """
        if getattr(self, "is_selected", True) and getattr(self, "display_in_string", True):
            text = self.alias_for_vector
            if text.strip():
                vec.append(text.strip())
        for sub in self.assigned_adders:
            sub.add_alias_to_vector(vec)

    def get_text_output(self) -> str:
        """What the sheet shows for this object.

        Java ``GenericObject.getTextOutput()`` (line 1897). ``TEXT`` in an HDC
        file is a USER OVERRIDE — something the player typed to replace the
        generated line — not a cached render of it. When it is absent the
        object describes itself; when it is present it wins outright, and no
        amount of fixing the display layer will change what that object prints.
        """
        return self.text_output.strip() or self.column2_output

    def nameless_column2_output(self) -> str:
        """The same line without the player's own name in front of it.

        Java sets the name aside, renders, and puts it back
        (GenericObject.java:2153) — the name is prepended by the renderer, so
        the only way to omit it is to make it briefly not exist.
        """
        holder = self._name
        self._name = ""
        try:
            return self.get_text_output()
        finally:
            self._name = holder

    @property
    def modifier_string(self) -> str:
        """Every modifier this object carries, as HD writes them on the sheet.

        Ported from ``GenericObject.getModifierString`` (GenericObject.java:2062).
        Advantages first, joined with ", "; then the limitations, the first of
        which opens with "; " instead. Both groups sort by total value, and the
        active-point note sits between them.

        This was a deliberate stub returning "" for as long as ``Modifier`` had
        no ``column2_output`` of its own — a partial port would have emitted
        confidently wrong strings, which is worse than nothing. Modifier has a
        real one now, so this can do its half.
        """
        mods = list(self.assigned_modifiers)

        # A framework's limitations are shown on each slot, unless the caller
        # has turned that off. HD reads the preference; absent one, it is on,
        # which is HD's own default.
        parent = self.parent
        if parent is not None and _show_common_limitations():
            for mod in parent.assigned_modifiers:
                # Java reads `getParentList().getAssignedModifiers()`, and a
                # List has already MOVED its private modifiers out of that
                # list into privateMods (List.separatePrivateMods). So a slot
                # never sees them — they belong to the pool, not to what it
                # holds. This engine keeps both in one list and partitions at
                # the point of use, so the skip has to be explicit here: a
                # VPP's private "Only For Chinese Magic" was being repeated on
                # every slot that did not already carry a Limited Power.
                if getattr(mod, "private", False):
                    continue
                if "VPP" in (mod.types or []):
                    continue
                from kirby_cost.objects.frameworks import is_multipower
                if mod.xmlid == "CHARGES" and is_multipower(parent):
                    continue
                shared = (mod.total_value < 0
                          or type(parent).__name__ == "VariablePowerPool")
                already = GenericObject.find_object_by_id(
                    self._assigned_modifiers, mod.xmlid)
                generic = mod.xmlid in ("GENERIC_OBJECT", "CUSTOM_MODIFIER",
                                        "MODIFIER")
                if shared and (already is None or generic):
                    mods.append(mod)

        mods.sort(key=lambda m: m.total_value)

        ret = ""
        for mod in mods:
            if (mod.total_value >= 0 and mod.display_in_string
                    and not mod.is_limitation):
                ret += ", " + mod.column2_output

        if self.display_active_cost and (
                self.active_cost != self.total_cost
                or self.real_cost != self.total_cost):
            ret += f" ({round_up(self.active_cost)} Active Points)"

        negatives = 0
        for mod in mods:
            if (mod.total_value < 0 or mod.is_limitation) and mod.display_in_string:
                negatives += 1
                ret += "; " if negatives == 1 else ", "
                ret += mod.column2_output
        return ret

    @property
    def adder_string(self) -> str:
        """Java ``GenericObject.getAdderString()`` (line 1185).

        Adders that are themselves groups, or that offer sub-adders, sort into
        a separate list that prints first; everything else follows. Both lists
        sort case-insensitively, and blank entries drop out.

        Subclasses override this freely (Sense sorts ANALYZE after
        DISCRIMINATORY, several others return ""), but the base existed in
        Java and did not here, so Money and EnvironmentalMovement — which
        inherit it — raised AttributeError from ``column2_output``.
        """
        group_aliases: List[str] = []
        plain_aliases: List[str] = []

        def collect(adder: 'GenericObject', into: List[str]) -> None:
            # display_in_string lives on Adder; a non-Adder child defaults to shown.
            if getattr(adder, 'is_selected', True) and getattr(adder, 'display_in_string', True):
                text = adder.alias_for_vector
                if text.strip():
                    into.append(text.strip())
            for sub in adder.assigned_adders:
                collect(sub, into)

        for adder in self.assigned_adders:
            is_group = (bool(adder.available_adders)
                        or getattr(adder, '_template_has_sub_adders', False)
                        or getattr(adder, 'is_group', False))
            if is_group and getattr(adder, 'is_selected', True):
                collect(adder, group_aliases)
            else:
                collect(adder, plain_aliases)

        group_aliases.sort(key=str.upper)
        plain_aliases.sort(key=str.upper)
        return ", ".join(group_aliases + plain_aliases)

    def _init(self, element) -> None:
        """
        Initialize this object from an XML element.
        
        This is called during object construction from XML.
        Subclasses should override this to handle their specific initialization.
        
        Args:
            element: XML element (lxml.etree.Element) containing object data
        """
        if element is None:
            return

        # The element's own TAG and XMLID, kept because they are facts of the
        # document that the class cannot re-derive. A CompoundPower is written
        # by HD as <POWER XMLID="COMPOUNDPOWER"> and a pool as
        # <VPP XMLID="GENERIC_OBJECT"> — framework identity lives in the tag,
        # and the xmlid does NOT follow from the Python class. Without these,
        # a rewrite guesses: CompoundPowers went back out as <GENERIC_OBJECT>,
        # which HERO Designer ignores inside POWERS, so a round trip through
        # our own writer silently cost Ravel two powers and 41 points. Our
        # loader read that same file back as complete, so nothing but HD itself
        # could catch it.
        self._source_tag = getattr(element, "tag", "") or ""
        self._source_xmlid = element.get("XMLID", "") or ""
        #: Which attributes the FILE actually stated. An HDC stores only
        #: overrides — precedence is XML, then the selected option, then the
        #: template — so a value that came from the template must not be
        #: written back as though the character had declared it. Doing so
        #: freezes template data into the file and the character stops
        #: following its template: writing a template-derived MINCOST="1.0"
        #: onto two of Ravel's skills made HD recost them 3 -> 2.
        #: A BuildNode (io/build_json.py) quacks like an element but has no
        #: keys(); an empty set means "no source spoke for this object", and
        #: everything it holds is then written as its own statement.
        _keys = getattr(element, "keys", None)
        #: Kept as a TUPLE, not a set: order is a fact of the document too,
        #: and lxml writes attributes in the order they were set.
        self._source_attr_order = tuple(_keys()) if callable(_keys) else ()
        self._source_attrs = frozenset(self._source_attr_order)
        self._decided_attrs = getattr(element, "decided", frozenset())
        #: The raw strings the document used. An attribute we did not change is
        #: echoed back exactly as written, so our formatting never introduces a
        #: difference: HD writes SELECTED="YES" and this engine would render the
        #: same boolean as "Yes" — a diff on 60 elements that means nothing.
        #: Child element tags the document carried. PROVIDES is template-
        #: derived on a sense power, and writing it back added two elements HD
        #: never wrote — the same "resolved value echoed as an override"
        #: mistake as MINCOST, one level down in the tree.
        try:
            self._source_child_tags = frozenset(c.tag for c in element)
        except TypeError:
            self._source_child_tags = frozenset()
        _get = getattr(element, "get", None)
        self._source_attr_values = (
            {k: element.get(k) for k in self._source_attr_order}
            if callable(_get) else {})

        # Everything declared in XML_ATTRS, read from one inventory that the
        # writer also uses. See kirby_cost/engine/xml_attrs.py for why this is
        # a table and not another hand-maintained list of getattr calls.
        self.read_xml_attrs(element)

        # The object's IDENTITY, when the source supplies one. Without this the
        # id is whatever `GenericObject._id_count` happened to reach while this
        # object was being constructed — unique within a process, meaningless
        # across loads. A consumer that has to find this object again then has
        # nothing to hold but the xmlid and the name, and the xmlid is a TYPE:
        # a character may carry several powers agreeing on both, so every such
        # key collides silently.
        #
        # Read on the normal load path (it was only read in
        # `read_element`, the child-descending path), so an HDC file's `ID`
        # and a build doc's `id` both survive into the loaded build.
        obj_id = XMLUtility.get_value(element, "ID")
        if obj_id:
            try:
                self._id = int(obj_id)
            except (ValueError, TypeError):
                pass

        # Parse basic attributes (apply ID translation for legacy XMLIDs)
        xmlid = XMLUtility.get_value(element, "XMLID")
        if xmlid:
            self.xmlid = GenericObject._id_translations.get(xmlid, xmlid)
        
        display = XMLUtility.get_value(element, "DISPLAY")
        if display:
            self._display = display

        # ALIAS="" is a statement, not an absence. Java tests the attribute's
        # PRESENCE (`check != null && element.getAttribute("ALIAS") != null`,
        # GenericObject.java:3166) where this tested its truthiness, so an
        # explicitly blank alias was discarded and the template's own name
        # survived in its place — 74 characters exported an Enhanced Perception
        # or a Naked Modifier under a name their file had deliberately cleared.
        alias = XMLUtility.get_value(element, "ALIAS")
        if alias or "ALIAS" in getattr(self, "_source_attrs", ()):
            self._alias = alias

        name = XMLUtility.get_value(element, "NAME")
        if name:
            self._name = name

        # NO fallback from display to name. `GenericObject.getDisplay()`
        # (GenericObject.java:1631-1634) blanks an empty display and returns
        # it; it never substitutes the name. The fallback that used to live
        # here -- "ensure display always has a usable value" -- made a named
        # object report its NAME as its type, so an .hde export printed
        # "Vodou Powers - gris gris bag powders" where HD prints nothing, and
        # a power called "Mojo Hand" reported itself where HD reports
        # "Hand-To-Hand Attack".
        #
        # Removed with the full gate green: 1450 passed, 0 skipped, including
        # the 91,221-string display-fidelity comparison and the three
        # authored characters. Nothing depended on it.
        
        # Parse cost attributes
        basecost = XMLUtility.get_value(element, "BASECOST")
        if basecost:
            try:
                self._base_cost = float(basecost)
                self.orig_base_cost = self._base_cost
                self._base_cost_from_xml = True
            except (ValueError, TypeError):
                pass
        
        lvlcost = XMLUtility.get_value(element, "LVLCOST")
        if lvlcost:
            try:
                self._level_cost = float(lvlcost)
            except (ValueError, TypeError):
                pass
        
        lvlval = XMLUtility.get_value(element, "LVLVAL")
        if lvlval:
            try:
                self._level_value = float(lvlval)
                # Provenance, as for BASECOST: an element that states its own
                # LVLVAL outranks the template, and apply_template must not
                # overwrite it. LIGHTNING_REFLEXES_ALL is the case that proves
                # it — the template's LVLVAL halves a cost the character file
                # has already fixed.
                self._level_value_from_xml = True
            except (ValueError, TypeError):
                pass
        
        levels = XMLUtility.get_value(element, "LEVELS")
        if levels:
            try:
                self._levels = int(levels)
            except (ValueError, TypeError):
                pass
        
        mincost = XMLUtility.get_value(element, "MINCOST")
        if mincost:
            try:
                self._minimum_cost = float(mincost)
                self.min_set = True
            except (ValueError, TypeError):
                pass
        
        maxcost = XMLUtility.get_value(element, "MAXCOST")
        if maxcost:
            try:
                self._max_cost = float(maxcost)
                self.max_set = True
            except (ValueError, TypeError):
                pass
        
        # Parse other attributes
        notes = XMLUtility.get_value(element, "NOTES")
        if notes is not None:
            self.notes = notes
        
        input_val = XMLUtility.get_value(element, "INPUT")
        if input_val is not None:
            self.input = input_val

        # Parse quantity
        quantity_str = XMLUtility.get_value(element, "QUANTITY")
        if quantity_str:
            try:
                self._quantity = int(quantity_str)
            except (ValueError, TypeError):
                pass

        # Parse types (comma-separated or multiple TYPE elements)
        type_str = XMLUtility.get_value(element, "TYPE")
        if type_str:
            self._types = [t.strip() for t in type_str.split(',') if t.strip()]
        
        # Parse TYPE child elements
        for type_elem in XMLUtility.children(element, "TYPE"):
            type_val = type_elem.text
            if type_val and type_val.strip() and type_val.strip() not in self._types:
                self._types.append(type_val.strip())

        # Folded in from restore_from_save, which ran immediately after
        # _init and re-read much of what it had just read. Kept because a
        # few of these are read NOWHERE else: TEXT, USE_END_RESERVE and
        # the ALIAS -> abbreviation fallback.
        if element is None:
            return
        
        # Call _init first to handle basic initialization
        
        # Restore saved state
        alias = XMLUtility.get_value(element, "ALIAS")
        if alias:
            self._alias = alias
            self.abbreviation = alias
        elif "ALIAS" not in getattr(self, "_source_attrs", ()) and not self._alias:
            # Java falls back to the display name only when the attribute is
            # ABSENT (`else if (alias == null)`, GenericObject.java:3617). This
            # tested `not self._alias`, which cannot tell a document that
            # cleared the alias from one that never carried it — so the fix one
            # read above, where ALIAS="" is finally honoured, was undone four
            # hundred lines later by the fallback firing on the empty string.
            self._alias = self._display
        
        text_output = XMLUtility.get_value(element, "TEXT")
        if text_output:
            self.text_output = text_output.strip()
        
        notes = XMLUtility.get_value(element, "NOTES")
        if notes is not None:
            self.notes = notes
        
        levels = XMLUtility.get_value(element, "LEVELS")
        if levels:
            try:
                self._levels = int(levels)
            except (ValueError, TypeError):
                pass
        
        basecost = XMLUtility.get_value(element, "BASECOST")
        if basecost:
            try:
                self._base_cost = float(basecost)
            except (ValueError, TypeError):
                pass
        
        multiplier = XMLUtility.get_value(element, "MULTIPLIER")
        if multiplier:
            try:
                self.multiplier = float(multiplier)
            except (ValueError, TypeError):
                self.multiplier = 1.0
        else:
            self.multiplier = 1.0
        
        obj_id = XMLUtility.get_value(element, "ID")
        if obj_id:
            try:
                self._id = int(obj_id)
            except (ValueError, TypeError):
                pass
        
        parent_id = XMLUtility.get_value(element, "PARENTID")
        if parent_id:
            try:
                self.parent_id = int(parent_id)
            except (ValueError, TypeError):
                pass
        
        position = XMLUtility.get_value(element, "POSITION")
        if position:
            try:
                self.position = int(position)
            except (ValueError, TypeError):
                pass
        
        name = XMLUtility.get_value(element, "NAME")
        if name:
            self._name = name
        
        use_end_reserve = XMLUtility.get_value(element, "USE_END_RESERVE")
        if use_end_reserve:
            self._use_end_reserve = use_end_reserve.strip().upper().startswith("Y")
        
    
    
    def _create_adder_from_xml(self, element) -> Optional['Adder']:
        """
        Create an Adder instance from XML element.
        
        Args:
            element: XML element containing adder data
            
        Returns:
            Adder instance or None
        """
        from kirby_cost.objects.adder import Adder
        
        xmlid = XMLUtility.get_value(element, "XMLID")
        if not xmlid:
            return None
        
        # Try to find in available adders first
        for available_adder in self.available_adders:
            if available_adder.xmlid == xmlid:
                # Clone the adder
                adder = Adder()
                adder.xmlid = available_adder.xmlid
                adder.display = available_adder.display
                adder.alias = available_adder.alias
                adder.base_cost = available_adder.base_cost
                adder.level_cost = available_adder.level_cost
                adder.level_value = available_adder.level_value
                return adder
        
        # Create new adder from XML
        adder = Adder()
        adder._init(element)
        return adder
    
    def _create_modifier_from_xml(self, element) -> Optional['Modifier']:
        """
        Create a Modifier instance from XML element.
        
        Args:
            element: XML element containing modifier data
            
        Returns:
            Modifier instance or None
        """
        from kirby_cost.objects.modifier import Modifier
        
        xmlid = XMLUtility.get_value(element, "XMLID")
        if not xmlid:
            return None
        
        # Try to find in available modifiers first
        for available_mod in self.available_modifiers:
            if available_mod.xmlid == xmlid:
                # Clone the modifier
                modifier = Modifier()
                modifier.xmlid = available_mod.xmlid
                modifier.display = available_mod.display
                modifier.alias = available_mod.alias
                modifier.base_cost = available_mod.base_cost
                modifier.level_cost = available_mod.level_cost
                modifier.level_value = available_mod.level_value
                modifier.is_limitation = available_mod.is_limitation
                return modifier
        
        # Create new modifier from XML
        modifier = Modifier()
        modifier._init(element)
        return modifier
    
    @property
    def does_damage(self) -> bool:
        """Check if this object does damage. Can be overridden by subclasses."""
        return self._does_damage

    @does_damage.setter
    def does_damage(self, value: bool) -> None:
        """Set whether this object does damage (used by attack subclasses)."""
        self._does_damage = value

    @property
    def is_power(self) -> bool:
        """
        Check if this object is a power (not a base characteristic/skill/etc).
        
        Converted from GenericObject.isPower() in Java.
        Can be overridden by subclasses for more complex logic.
        """
        if self._is_equipment:
            return True
        if self.main_power is not None:
            return self.main_power.is_power
        return self._is_power
    
    def fraction(self, value: float) -> str:
        """
        Convert a decimal value to a fraction string.
        
        Examples:
            0.25 -> "1/4"
            0.5 -> "1/2"
            0.75 -> "3/4"
            1.0 -> "1"
            1.25 -> "1 1/4"
        """
        if value == 0.0:
            return "0"
        
        sign = ""
        if value < 0.0:
            sign = "-"
            value = abs(value)
        
        whole = int(value)
        fractional = value - whole
        
        if fractional == 0.0:
            return sign + str(whole) if whole != 0 else "0"
        
        # Common fractions
        fraction_map = {
            0.25: "1/4",
            0.5: "1/2",
            0.75: "3/4",
            0.125: "1/8",
            0.375: "3/8",
            0.625: "5/8",
            0.875: "7/8",
            0.2: "1/5",
            0.4: "2/5",
            0.6: "3/5",
            0.8: "4/5",
            0.333: "1/3",
            0.667: "2/3",
        }
        
        # Find closest match
        closest_frac = None
        min_diff = float('inf')
        for frac_val, frac_str in fraction_map.items():
            diff = abs(fractional - frac_val)
            if diff < min_diff:
                min_diff = diff
                closest_frac = frac_str
        
        # If close enough, use it
        if min_diff < 0.01:
            if whole > 0:
                return sign + f"{whole} {closest_frac}"
            return sign + closest_frac
        
        # Otherwise, return decimal
        if whole > 0:
            return sign + f"{whole}.{int(fractional * 100)}"
        return sign + f"{fractional:.2f}"
    
    @property
    def column2_output(self) -> str:
        """
        Get the column 2 output string for display.
        
        This is the default implementation. Subclasses should override
        for custom formatting.
        """
        result = self._alias
        if self.input and self.input.strip():
            result = result + ": " + self.input
        if self.comments and self.comments.strip():
            result = result + " (" + self.comments + ")"
        return result
    


def _show_common_limitations() -> bool:
    """Whether a framework's limitations repeat on every slot.

    HD reads this preference (GenericObject.java:2067). Defaults to True, which
    is HD's own default, so a missing preference does not silently drop
    limitations a character actually has.
    """
    try:
        from kirby_cost.core.context import EngineContext
        return bool(EngineContext.prefs().show_common_limitations)
    except Exception:  # noqa: BLE001
        return True


def option_alias(adder) -> str:
    """What HD would print for this adder's selected option.

    HD reads ``getSelectedOption().getAlias()`` — the template's option object.
    This loader never resolves that object for adders, so ``selected_option`` is
    None on every one of them and the display code below, which is a faithful
    port, had nothing to read.

    The document states the same string outright. HD writes OPTION_ALIAS from
    the option it selected, so the file's own value IS the option's alias:
    ``OPTION_ALIAS="(Frequently"`` on a Physical Complication's OCCURS adder.
    Using it is not an approximation; it is the same string by a shorter route,
    and it keeps this a display-only change. Resolving the option objects
    properly belongs in the loader, where it would also touch cost paths
    (Skill reads ``available_adders``), and that is a separate job with its own
    parity risk.
    """
    option = getattr(adder, "selected_option", None)
    if option is not None and (option.alias or "").strip():
        return option.alias
    return getattr(adder, "source_option_alias", "") or ""


def is_6e() -> bool:
    """Whether the character being displayed is costed against a 6E template.

    Java asks ``HeroDesigner.getActiveTemplate().is6E()``. This engine never
    calls ``EngineContext.set_active_template``, so ``active_template()`` is
    None everywhere and every such check silently took its 5E branch — a
    martial maneuver's killing damage came out "HKA 0 1/2d6" where HD writes
    "HKA 2d6", because the 5E branch halves the pre-STR damage classes.

    Read off the hero instead, the same way ``Template.is6E()`` does: the id
    contains "6E", or it is unknown and the Main6E bootstrap applies.
    """
    try:
        from kirby_cost.core.context import EngineContext
        hero = EngineContext.active_hero()
    except Exception:  # noqa: BLE001
        return True
    tid = getattr(hero, "original_template_id", None) or "Main6E"
    return "6E" in tid



def active_hero_objects(include_equipment: bool = False) -> List['GenericObject']:
    """The active hero's powers, flattened one level into CompoundPower
    children -- the shape three of the "hero-level read" modifiers each
    walk by hand in Java: ``AffectsPhysicalWorld.java:64-68`` (looking for a
    Desolidification), ``DoubleEnduranceCost.java:58-62`` and
    ``ENDReserveOrEND.java:58-61`` (looking for an EnduranceReserve). Every
    power on ``HeroDesigner.getActiveHero().getPowers()``, plus, for each
    CompoundPower among them, its constituent powers -- never the framework
    slots a ``List`` holds, which none of those three Java loops descend into.

    ``include_equipment`` adds the equipment list flattened the same way, for
    a caller that needs it too. Returns ``[]`` when no hero is active, which
    is how a blank-character context (the prototype matrix) answers "nothing
    to scan" without a null check at every call site.
    """
    from kirby_cost.core.context import EngineContext
    hero = EngineContext.active_hero()
    if hero is None:
        return []

    from kirby_cost.objects.powers.compound_power import CompoundPower

    def flatten(objects) -> List['GenericObject']:
        out: List['GenericObject'] = []
        for o in objects or ():
            out.append(o)
            if isinstance(o, CompoundPower):
                out.extend(getattr(o, "powers", None) or ())
        return out

    result = flatten(getattr(hero, "powers", None))
    if include_equipment:
        result += flatten(getattr(hero, "equipment", None))
    return result


def compute_end_usage(obj, ap_per_end: int) -> int:
    """``GenericObject.getEndUsage`` (GenericObject.java:1775-1850).

    Lives here, not on one subclass, because in Java it is the BASE
    implementation and everything inherits it. This engine had it on `Power`
    only, leaving `GenericObject` and `Characteristic` with stubs that
    returned `self.end` or a flat 0 -- so a Strength or Leaping bought as a
    POWER reported no END at all, where Hero Designer prints its cost.

    `ap_per_end` is a parameter because the callers disagree on how to obtain
    it: a Characteristic's depends on the character's template (the heroic STR
    rate), a Power's on whether it uses END at all.
    """
    from kirby_cost.core.context import EngineContext
    from kirby_cost.objects.base import GenericObject, option_alias

    active_cost = obj.active_cost
    end_multiplier = 1.0

    # Collect all modifiers (assigned + parent list)
    all_modifiers = list(obj.assigned_modifiers)
    parent = obj._parent
    if obj.main_power:
        parent = obj.main_power.parent

    if parent:
        all_modifiers.extend(parent.assigned_modifiers)

    # CHARGES modifier: No END cost
    if GenericObject.find_object_by_id(all_modifiers, "CHARGES"):
        ap_per_end = 0

    # COSTSEND modifier
    costs_end_mod = GenericObject.find_object_by_id(all_modifiers, "COSTSEND")
    if costs_end_mod:
        # Get AP per END from rules
        active_hero = EngineContext.active_hero()
        if active_hero and active_hero.rules:
            ap_per_end = active_hero.rules.ap_per_end
        if (costs_end_mod.selected_option and 
            costs_end_mod.selected_option.xmlid == "HALFEND"):
            end_multiplier = 0.5

    # REDUCEDEND modifier
    reduced_end_mod = GenericObject.find_object_by_id(all_modifiers, "REDUCEDEND")
    if reduced_end_mod:
        if (reduced_end_mod.selected_option and
            reduced_end_mod.selected_option.xmlid == "HALFEND"):
            end_multiplier = 0.5
        else:
            ap_per_end = 0  # No END cost
        # Recalculate active cost without REDUCEDEND
        active_cost = obj._compute_active_cost(reduced_end_mod.xmlid)

    # COSTSENDONLYTOACTIVATE modifier
    costs_only_activate_mod = GenericObject.find_object_by_id(all_modifiers, "COSTSENDONLYTOACTIVATE")
    if costs_only_activate_mod:
        # Recalculate active cost without this modifier
        active_cost = obj._compute_active_cost(costs_only_activate_mod.xmlid)

    # INCREASEDEND modifier
    increased_end_mod = GenericObject.find_object_by_id(all_modifiers, "INCREASEDEND")
    if increased_end_mod:
        # Check for CIRCUMSTANCE adder
        circumstance_adder = GenericObject.find_object_by_id(
            increased_end_mod.assigned_adders, "CIRCUMSTANCE"
        )
        if not circumstance_adder and increased_end_mod.selected_option:
            level_value = increased_end_mod.selected_option.level_value
            end_multiplier = round_half_up(level_value)

    # Handle Automaton defense cost multiplier
    # (Reduces active cost for END calculation if NOSTUN automaton)
    active_hero = EngineContext.active_hero()
    if (obj.types and "DEFENSE" in obj.types and 
        active_hero and active_hero.powers):
        automaton = GenericObject.find_object_by_id(active_hero.powers, "AUTOMATON")
        if (automaton and automaton.selected_option and
            automaton.selected_option.xmlid.upper().startswith("NOSTUN")):
            # Divide active cost by defense multiplier for END calculation
            defense_mult = getattr(automaton, 'get_defense_cost_multiplier', lambda: 1)()
            if defense_mult != 0:
                active_cost = active_cost / float(defense_mult)

    # Calculate base END cost
    end_cost = 0.0
    if ap_per_end != 0:
        end_cost = active_cost / float(ap_per_end)

    # Minimum 1 END if active cost > 0 and we have an AP per END
    if round_half_down(end_cost) == 0 and active_cost > 0.0 and ap_per_end != 0:
        end_cost = 1.0

    # Round before applying multiplier
    end_cost = round_half_down(end_cost)

    # Apply multiplier
    end_cost = end_cost * end_multiplier

    # Minimum 1 END after multiplier if active cost > 0
    if round_half_down(end_cost) == 0 and active_cost > 0.0 and ap_per_end != 0:
        end_cost = 1.0

    # Ensure non-negative
    if end_cost < 0.0:
        end_cost = 0.0

    # Store and return the END cost
    obj.end = int(round_half_down(end_cost))
    return obj.end
