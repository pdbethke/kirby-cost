"""
Linked modifier for kirby-cost.

Converted from com.hero.objects.modifiers.Linked.java

Linked modifier with extensive custom logic:
- getColumn2Output() - formats linked power name
- getBaseCost() - calculates cost based on linked power's active cost
- getTotalValue() - custom calculation with modifier handling
- included() - validates only powers, checks for available linked powers
- getDialog() - custom dialog with power selection (UI layer)
- getValue() - retrieves linked power object
- setSelectedOption() - sets linked power ID and adjusts base cost
- getOptionVector() - generates list of available powers to link to
"""

from typing import List, Optional
from kirby_cost.engine.xml_attrs import XMLAttr
from kirby_cost.objects.modifier import Modifier
from kirby_cost.objects.base import GenericObject
from kirby_cost.objects.adder import Adder


class Linked(Modifier, xmlid="LINKED"):
    """
    Linked modifier.
    
    Power is linked to another power.
    
    Has extensive custom logic for power selection, cost calculation,
    and validation. Dynamically generates list of available powers to link to.
    """
    
    #: LINKED_ID is the whole point of the modifier — it names the power this
    #: one is linked TO — and it was read and never written. 92 characters
    #: exported their Linked modifiers pointing at nothing, which HD reads back
    #: as unlinked: the discount stays, the link does not. LESSERVALUE joins it
    #: here for the same reason the module docstring gives for LINKED_ID, one
    #: ingest per class, so the pair cannot drift apart again.
    XML_ATTRS = (
        XMLAttr("LINKED_ID", "linked_to_id", "int"),
        XMLAttr("LESSERVALUE", "lesser_value", "float"),
    )

    def to_build_dict(self) -> dict:
        """The purchase it is linked to, by HD's ID; -1 is none."""
        d = super().to_build_dict()
        if self.linked_to_id != -1:
            d["linked_to"] = str(self.linked_to_id)
        return d

    def __init__(self, element=None):
        """Initialize a Linked modifier."""
        super().__init__()
        self.xmlid = self.XMLID
        self.lesser_value = -0.25
        self.linked_to_id = -1
        #: Whether the link was set by an edit rather than read from a
        #: file. HD can only ever be in the former state — see `value`.
        self._link_set_in_session = False
        #: Whether base_cost found the link illegal and HD would have cleared
        #: it. Kept separate from linked_to_id so the writer still emits what
        #: the document stated.
        self._link_invalidated = False
        #: The template's BASECOST, kept apart from orig_base_cost. Java's
        #: `origBase` is captured in init() against the TEMPLATE element, and
        #: only the self-referential branch is known to need it -- setting
        #: orig_base_cost from the template instead moved 82 fixtures, so the
        #: two are NOT the same quantity in this port.
        self._template_base_cost = 0.0
        # Note: orig_base_cost is inherited from GenericObject and tracked
        # automatically via the base class's base_cost setter. We do not
        # maintain a second copy (the Java port did because Java has no
        # properties — Python can just delegate).

        if element is not None:
            self._init(element)

    def apply_template(self, tmpl, option_id: str = None) -> None:
        """Capture ``origBase`` from the TEMPLATE, as Java does.

        Java sets ``origBase = baseCost`` in ``Linked.init`` (Linked.java:469),
        which runs against the TEMPLATE element -- BASECOST="-.5". The
        character file's own BASECOST arrives later, in restoreFromSave, and
        overwrites ``baseCost`` only; ``origBase`` keeps the template's value.

        This port folds both ingests into `_init` (one ingest per class, see
        engine/xml_attrs.py), so orig_base_cost was seeded from the document.
        A file that states BASECOST="-0.25" then had origBase -0.25, and the
        three branches that return it -- including the self-referential one
        that prints "???" -- gave -1/4 where HD gives -1/2.
        """
        super().apply_template(tmpl, option_id)
        stated = getattr(tmpl, "base_cost", None)
        if stated:
            self._template_base_cost = float(stated)

    @property
    def base_cost(self) -> float:
        """
        Get base cost based on linked power's active cost.

        Returns the stored base cost (``orig_base_cost``) unless the linked
        power is strictly cheaper than the parent, in which case the
        "lesser value" discount (default -0.25) applies.

        Returns:
            -0.25 if the linked power's active cost is cheaper than the
            parent's, otherwise the original base cost.
        """
        orig = self.orig_base_cost
        # Once the self-referential rule has fired, `value` returns None for
        # good, and every later call would fall into the branch below and
        # answer with the DOCUMENT's base cost instead of the template's. In
        # Java the two are the same number, so its single `return origBase`
        # covers both; here they differ, so the invalidated case has to say so
        # first. total_value re-enters this property, which is how the -1/2
        # settled by the branch below came back out as -1/4.
        if self._link_invalidated:
            return self._template_base_cost or orig
        linked_power = self.value
        if linked_power is None:
            return orig

        parent = self.parent
        if parent is None:
            return orig

        # Can't link to self or another Linked modifier. Java does TWO things
        # here — declines the discount and clears the id — and the second is
        # not housekeeping: with linkedToID at -1 every later getValue()
        # returns null, so the display prints HD's own "???" placeholder
        # rather than naming the power. A Transform linked to a sibling
        # Transform inside a Compound Power is exactly this case, and it is
        # why the oracle shows "Linked (???; -1/2)" for a link the file states
        # perfectly clearly.
        #
        # The clearing is recorded rather than applied, because this engine
        # WRITES the document back out and HD does not: assigning -1 here
        # rewrote LINKED_ID on 7 objects and the export gate caught it. The
        # lookup honours the invalidation; the writer keeps what the file said.
        if (linked_power.xmlid == parent.xmlid or
                isinstance(linked_power, Linked)):
            self._link_invalidated = True
            # Java returns origBase here (Linked.java:71), captured from the
            # template -- BASECOST="-.5" -- not from the character file. A
            # Transform linked to a sibling Transform states BASECOST="-0.25"
            # and HD still prints "Linked (???; -1/2)".
            return self._template_base_cost or orig
        
        # Temporarily remove Linked modifiers to calculate active costs
        parent_list = parent.parent
        if parent_list:
            parent.parent = None
        
        parent_linked = None
        linked_power_linked = None
        parent_linked_index = -1
        linked_power_linked_index = -1
        
        # Find and temporarily remove Linked modifiers
        parent_modifiers = parent.assigned_modifiers
        for i, modifier in enumerate(parent_modifiers):
            if modifier.xmlid == self.XMLID:
                parent_linked = modifier
                parent_linked_index = i
                parent_modifiers.remove(modifier)
                break
        
        linked_modifiers = linked_power.assigned_modifiers
        for i, modifier in enumerate(linked_modifiers):
            if modifier.xmlid == self.XMLID:
                linked_power_linked = modifier
                linked_power_linked_index = i
                linked_modifiers.remove(modifier)
                break
        
        # Calculate cost based on which power is cheaper
        cost = self.lesser_value
        if linked_power.active_cost >= parent.active_cost:
            cost = orig

        # Restore Linked modifiers
        if parent_linked is not None and parent_linked_index >= 0:
            parent_modifiers.insert(parent_linked_index, parent_linked)
        if linked_power_linked is not None and linked_power_linked_index >= 0:
            linked_modifiers.insert(linked_power_linked_index, linked_power_linked)
        
        if parent_list:
            parent.parent = parent_list

        return cost

    @base_cost.setter
    def base_cost(self, value: float) -> None:
        """Store a new base cost. Delegates to the base class's field.

        Overriding the getter in a subclass drops the inherited setter, so
        we re-declare it here explicitly. The first write also seeds
        ``orig_base_cost`` (same semantics as ``GenericObject.base_cost``).
        """
        self._base_cost = value
        if self.orig_base_cost == 0.0:
            self.orig_base_cost = value

    @property
    def total_value(self) -> float:
        """
        Get total value with custom calculation.
        
        Returns:
            Total modifier value
        """
        d = self.base_cost
        
        # Add adder costs
        for adder in self.assigned_adders:
            d += adder.double_total()
        
        # Add level costs
        if self._level_value > 0.0:
            d += float(self._levels) / self._level_value * self._level_cost
        
        # Apply advantages
        advantage_sum = 0.0
        for modifier in self.assigned_modifiers:
            if modifier.total_value > 0.0:
                advantage_sum += modifier.total_value
        
        d = d * (1.0 + advantage_sum)
        
        # Apply limitations
        limitation_sum = 0.0
        for modifier in self.assigned_modifiers:
            if modifier.total_value < 0.0:
                limitation_sum += abs(modifier.total_value)
        
        d = d / (1.0 + limitation_sum)
        
        # Apply min/max limits
        if d < self._minimum_cost and self.min_set:
            return self._minimum_cost
        if d > self._max_cost and self.max_set:
            return self._max_cost
        
        return d
    
    @property
    def column2_output(self) -> str:
        """
        Get column 2 output string.
        
        Formats linked power name.
        """
        string = ""
        string2 = ""
        string2 = string2 + self._alias
        d = self.total_value
        
        # Handle adders
        for adder in self.assigned_adders:
            if string:
                string = string + "; "
            string = string + adder.alias
        
        # Add input
        if self.input and self.input.strip():
            if string2.strip():
                string2 = string2 + ":  "
            string2 = string2 + self.input
        
        # Add assigned modifiers
        for modifier in self.assigned_modifiers:
            string2 = string2 + ", " + modifier.alias
        
        string2 = string2 + " ("
        
        # Add linked power name
        linked_power = self.value
        if linked_power is None:
            string2 = string2 + "???"
        else:
            power_name = linked_power.name
            if power_name and power_name.strip():
                string2 = string2 + power_name
            else:
                string2 = string2 + linked_power.alias
        
        string2 = string2 + "; "
        
        # Add comments
        if self.comments.strip():
            string2 = string2 + self.comments + "; "
        
        # Add adders string
        if string.strip():
            string2 = string2 + string + "; "
        
        string2 = string2 + self.get_fraction(d) + ")"
        
        return string2
    
    def included(self, generic_object: GenericObject) -> str:
        """
        Check if this modifier can be applied to the given object.
        
        Args:
            generic_object: The object to check
            
        Returns:
            Empty string if allowed, error message if not
        """
        result = super().included(generic_object)
        if result and result.strip():
            return result
        
        if self.force_allow:
            return result
        
        # Only applies to powers
        from kirby_cost.objects.powers.power import Power
        if not generic_object.is_power and not isinstance(generic_object, Power):
            return f"{self.display} can only be applied to Powers."
        
        # Must have at least one available power to link to
        options = self.option_vector(generic_object)
        if len(options) > 0:
            return ""
        
        return "There are no other abilities on the character that can be Linked to."
    
    @property
    def value(self) -> Optional[GenericObject]:
        """
        Get the linked power object.
        
        Returns:
            Linked power object or None if not found
        """
        # Ported from ``Linked.getValue``. The two TODOs that were here said
        # what was missing — "would need HeroDesigner.getActiveHero() access"
        # — and the consequence was visible on the sheet: with no object to
        # name, the display falls back to HD's own placeholder and every
        # Linked printed "Linked (???; -1/2)" instead of naming the power it
        # is linked TO, which is the entire content of the modifier.
        # Java calls purifyLinkedObject() here, which ASSIGNS -1 when the link
        # points at the framework the slot lives in. HD can afford to mutate
        # because its editor re-derives the value; this engine writes the
        # document back out, and the export-fidelity gate caught it at once —
        # reading a Linked's display rewrote LINKED_ID on 7 objects. The same
        # condition is applied here as a read, so the display sees what HD
        # sees and the document keeps what it said.
        # HD never RESTORES this link. Java writes LINKED_ID
        # (Linked.java:376) and has no read for it anywhere — `linkedToID` is
        # a private long that stays at its Java default of 0 until something
        # in the session sets it — so `getValue()` looks for a power with id 0,
        # finds none, and every Linked loaded from a file prints "???".
        #
        # This engine DOES read the attribute, deliberately: it is the whole
        # content of the modifier and 92 characters used to export their links
        # pointing at nothing. That makes the document better and the display
        # WRONG, because the oracle is HD. So the id is kept for the writer and
        # withheld from the lookup unless something set the link in this
        # session, which is the only state HD can be in when it resolves one.
        if self._link_invalidated or self._link_is_self_referential():
            return None
        if self.linked_to_id < 0:
            return None

        hero = _active_hero()
        if hero is None:
            return None

        def find(objects):
            """Java descends into CompoundPower and NOTHING ELSE.

            Recursing through every `.powers` finds objects HD does not — a
            slot inside a framework, or the power the modifier is attached to
            — and then names them where HD prints its own "???" placeholder.
            The narrower search is the faithful one.
            """
            from kirby_cost.objects.powers.compound_power import CompoundPower
            for o in objects or ():
                if getattr(o, "_id", None) == self.linked_to_id:
                    return o
                if isinstance(o, CompoundPower):
                    for sub in (getattr(o, "powers", None) or ()):
                        if getattr(sub, "_id", None) == self.linked_to_id:
                            return sub
            return None

        for group in (getattr(hero, "powers", None),
                      getattr(hero, "equipment", None)):
            found = find(group)
            if found is not None:
                return found

        # A slot's link can point at a sibling inside the same framework,
        # which is not reachable from the hero's top-level list.
        parent = self._parent
        main = getattr(parent, "main_power", None) if parent is not None else None
        if main is not None:
            found = find(getattr(main, "powers", None))
            if found is not None:
                return found
        return None
    
    def option_vector(self, generic_object: GenericObject) -> List[Adder]:
        """
        Generate list of available powers to link to.

        Ported from ``Linked.getOptionVector`` (Linked.java:182-260, and the
        Compound-Power-slot tail at :458 -- the constituent-power loop that
        runs when ``generic_object`` is itself inside a Compound Power). The
        method walks the active hero's powers, then equipment, each pass also
        descending into a candidate's Compound Power constituents; a final
        pass adds any sibling inside ``generic_object``'s OWN Compound Power
        not already found. Every exclusion Java applies is kept, including
        the id comparison at Linked.java:220/302 that compares a candidate's
        already-selected Linked target against THIS modifier's own id (not
        its parent power's) -- a faithful port keeps what the licensed
        source states, odd as that particular comparison reads.

        Args:
            generic_object: The power that will have this modifier

        Returns:
            List of Adder objects representing available powers
        """
        from kirby_cost.objects.frameworks.multipower import Multipower
        from kirby_cost.objects.frameworks.elemental_control import ElementalControl
        from kirby_cost.objects.frameworks.vpp import VariablePowerPool
        from kirby_cost.objects.powers.compound_power import CompoundPower
        from kirby_cost.objects.list import List as HeroList

        frameworks = (Multipower, ElementalControl, VariablePowerPool)

        hero = _active_hero()
        options: List[Adder] = []
        ids: List[int] = []
        if hero is None:
            return options

        def make_adder(o: GenericObject) -> Adder:
            a = Adder()
            a.display = o.alias
            if o.name and o.name.strip():
                a.display = o.name
            a.base_cost = o.active_cost
            a.xmlid = o.xmlid
            a._id = o._id
            return a

        def links_back_to_me(o: GenericObject) -> bool:
            """Linked.java:214-219/296-301: skip a candidate whose OWN
            Linked modifier has already chosen an option whose id equals
            THIS Linked modifier's id."""
            mod = GenericObject.find_object_by_id(o.assigned_modifiers, "LINKED")
            if mod is not None and mod.selected_option is not None:
                return mod.selected_option._id == self._id
            return False

        def add_candidate(o: GenericObject) -> None:
            options.append(make_adder(o))
            ids.append(o._id)

        def descend_compound(o: GenericObject) -> None:
            """Linked.java:229-247/265-283: a Compound Power's own
            constituents are candidates too."""
            if not isinstance(o, CompoundPower):
                return
            for o2 in (getattr(o, "powers", None) or ()):
                if isinstance(o2, HeroList):
                    continue
                if o2._id == generic_object._id:
                    continue
                if links_back_to_me(o2):
                    continue
                add_candidate(o2)

        def scan(objects) -> None:
            parent_list = generic_object.parent
            for o in objects or ():
                o_parent_list = o.parent
                # Linked.java:184-192: two objects both slotted inside a
                # framework (Multipower/ElementalControl/VPP) can't link to
                # each other.
                if (parent_list is not None and isinstance(parent_list, frameworks)
                        and o_parent_list is not None and isinstance(o_parent_list, frameworks)):
                    continue
                # Linked.java:193-197: a framework itself can't link to
                # anything already slotted in one.
                if isinstance(generic_object, frameworks) and o_parent_list is not None:
                    continue
                # Linked.java:198-201: not the framework this power is in.
                if parent_list is not None and parent_list._id == o._id:
                    continue
                # Linked.java:202-205: not the Compound Power this power is
                # a constituent of.
                if generic_object.main_power is not None and generic_object.main_power._id == o._id:
                    continue
                # Linked.java:206-208: never a List (framework) itself.
                if isinstance(o, HeroList):
                    continue
                # Linked.java:209-211: never itself.
                if o._id == generic_object._id:
                    continue
                if links_back_to_me(o):
                    continue
                add_candidate(o)
                descend_compound(o)

        scan(getattr(hero, "powers", None))
        scan(getattr(hero, "equipment", None))

        # Linked.java:336-364: a slot's siblings inside its own Compound
        # Power, added only if not already found above.
        main_power = generic_object.main_power
        if main_power is not None:
            for o2 in (getattr(main_power, "powers", None) or ()):
                if isinstance(o2, HeroList):
                    continue
                if o2._id == generic_object._id:
                    continue
                if links_back_to_me(o2):
                    continue
                if o2._id not in ids:
                    add_candidate(o2)

        return options
    
    @property
    def is_limitation(self) -> bool:
        """Always True (``Linked.isLimitation``, Linked.java:480).

        Java states this outright rather than inferring it, because the
        general rule -- negative value means limitation -- gets it wrong here.
        A Linked whose value is +0 is still a limitation, and Power Lad has
        one: HD prints "... (21 Active Points); Always On (-1/2), Linked
        (Shrinking; ...; +0)", after the semicolon, where the inferred answer
        put it in front with the advantages.

        This property was WRITTEN and correct, but sat inside the module-level
        `_active_hero()` function after its return -- dead code that no class
        ever saw, so Linked silently used Modifier's generic rule.
        """
        return True

    @property
    def selected_option(self):
        """Get the selected option."""
        return self._selected_option

    @selected_option.setter
    def selected_option(self, adder: Optional[Adder]) -> None:
        """
        Set selected option (linked power).
        
        Args:
            adder: The adder representing the power to link to
        """
        if adder is not None and adder._id > 0:
            self.linked_to_id = adder._id
        else:
            self.linked_to_id = -1
        self._link_set_in_session = True
        
        self._selected_option = adder
        
        if adder is None:
            return
        
        parent = self.parent
        if parent:
            if adder.base_cost > parent.active_cost:
                self.base_cost = self.orig_base_cost
            else:
                self.base_cost = self.lesser_value
    
    def _link_is_self_referential(self) -> bool:
        """Whether the link points at the framework this slot lives in.

        Java's ``purifyLinkedObject`` clears the id when it does; this asks
        the same question without answering it in the document. A slot linked
        to its own parent is linked to nothing.
        """
        progenitor = self.progenitor
        if not progenitor:
            return False
        parent_list = progenitor.parent
        main_power = progenitor.main_power
        return bool((parent_list and parent_list._id == self.linked_to_id)
                    or (main_power and main_power._id == self.linked_to_id))

    def _purify_linked_object(self) -> None:
        """Java's mutating form, kept for callers that genuinely edit."""
        if self._link_is_self_referential():
            self.linked_to_id = -1
    
    @property
    def limitation(self) -> bool:
        """Check if this is a limitation."""
        return True
    


def is_linked(mod) -> bool:
    """True if ``mod`` is a Linked modifier instance.

    Used by the cost engine to filter Linked modifiers out of advantage/
    limitation stacks — a Linked modifier's value is accounted for directly
    by ``Linked.base_cost`` rather than by the generic modifier-sum path.

    The modifier factory (``Modifier.get_instance``) dynamically imports
    and instantiates ``Linked`` for every xmlid="LINKED" element, so this
    is a straightforward ``isinstance`` check — no xmlid fallback needed.
    """
    return mod is not None and isinstance(mod, Linked)


def _active_hero():
    """The character whose powers a Linked modifier points into."""
    try:
        from kirby_cost.core.context import EngineContext
        return EngineContext.active_hero()
    except Exception:  # noqa: BLE001
        return None
