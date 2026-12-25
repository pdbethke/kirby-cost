"""The builder: make and change builds through the engine.

Two-databases spec §4a. Layered so each layer is usable on its own:

All four work on the CURATED build doc (`kirby_cost.io.build_json`), the
shape a relational store keeps, so a stored row and an edit's payload are
the same thing (Peter, 2026-11-25).

1. `edits` — add, replace or remove a purchase in a build doc by HD ``ID``,
   refusing by name anything that does not fit (a campaign's overrides over
   a codex base; an AI's proposed changes).

2. `purchases` — a purchase named by XMLID (levels, name, option, adders,
   modifiers) made into an element, every name checked against the
   template; costs come from the template when the build is loaded.

3. `new` — a new, empty build on any HD template (an NPC, a base, a
   vehicle), holding exactly the characteristics HD gives it.

4. `verdict` — `judge(doc)`: the build costed, and every problem in the
   engine's own words (a modifier HD refuses; points over budget; gear the
   campaign's economy does not allow, `gear`).

5. `limits` — `PowerLevel` and `Limit`: a campaign's power level, the
   ceilings `judge` holds a build to (character-workshop spec §5.2).

6. `vpp_restriction` — `permits(PoolRestriction, effects)`: whether a power's
   special effects fit a Variable Power Pool's restriction (lift plan R17);
   `limits_to_a_class` (is the pool limited, from its modifiers) and
   `restriction_for` (the pool's restriction from that and its labels).
"""
from kirby_cost.builder.edits import (
    Add, Edit, EditConflict, Remove, Replace, apply, ids, purchases,
)
from kirby_cost.io.build_json import Section
from kirby_cost.builder.new import Template, new_build
from kirby_cost.builder.verdict import BuildVerdict, Problem, judge
from kirby_cost.builder.gear import Gear, GearEconomy, ListedItem
from kirby_cost.builder.limits import (
    AddedDamage, BOOK_DAMAGE_ADVANTAGES, DamageAdvantage, Limit, LimitError, PowerLevel,
)
from kirby_cost.builder.purchases import (
    AliasedPick, CompoundPurchase, DefensePurchase, DefinedPick, Kind, MultipowerPurchase, NestedPick, NotInTemplate, Pick, Purchase,
    RemovedFromCampaign, Slot, VariablePowerPoolPurchase,
    buy, buy_compound, buy_multipower, buy_variable_power_pool, element,
)
from kirby_cost.builder.vpp_restriction import (
    CLASS_LIMITATIONS, PoolRestriction, RestrictionState, RestrictionUnknown, SpecialEffect,
    limits_to_a_class, permits, restriction_for,
)

__all__ = [
    "Add", "AddedDamage", "AliasedPick", "CompoundPurchase", "DefinedPick", "buy_compound", "BOOK_DAMAGE_ADVANTAGES", "BuildVerdict", "DamageAdvantage", "Edit", "EditConflict", "Gear", "GearEconomy", "Kind", "Limit", "LimitError", "ListedItem", "PowerLevel", "Problem", "judge", "NestedPick", "NotInTemplate", "Pick",
    "DefensePurchase", "MultipowerPurchase", "RemovedFromCampaign", "VariablePowerPoolPurchase", "buy_variable_power_pool", "Purchase", "Slot", "buy_multipower", "Remove", "Replace", "Section", "Template", "apply", "buy",
    "element", "ids", "new_build", "purchases",
    "CLASS_LIMITATIONS", "PoolRestriction", "RestrictionState", "RestrictionUnknown",
    "SpecialEffect", "limits_to_a_class", "permits", "restriction_for",
]
