"""The VPP special-effect restriction: may a power go into this pool?

Lost in kirby-api 70ad60f with the reconfigure driver that called kirby-api's
``kirby/builds/power_categories.py::intersects``; that function's cases
(kirby-api ``tests/builds/test_power_categories_repo.py``) are retargeted
here, plus the state kirby-api had no word for: a pool whose restriction
could not be read (UNLABELLED) refuses, where an empty allowed-set used to
read as unrestricted. Category slugs are synthetic.
"""
from __future__ import annotations

import pytest

from kirby_cost.builder.vpp_restriction import (
    PoolRestriction,
    RestrictionUnknown,
    SpecialEffect,
    permits,
)


def fx(*names: str) -> frozenset[SpecialEffect]:
    return frozenset(SpecialEffect.of(n) for n in names)


def test_unrestricted_permits_anything():
    pool = PoolRestriction.unrestricted()
    assert permits(pool, fx("force")) is True
    assert permits(pool, fx()) is True


def test_limited_needs_an_overlap():
    pool = PoolRestriction.limited_to(fx("magic"))
    assert permits(pool, fx("force")) is False
    assert permits(pool, fx("magic", "force")) is True


def test_an_empty_proposal_fails_a_limited_pool():
    """An unlabelled power cannot show it belongs to a 'magic only' pool."""
    assert permits(PoolRestriction.limited_to(fx("magic")), fx()) is False


def test_unlabelled_refuses():
    """A pool whose restriction could not be read is not unrestricted: asking
    it raises, so no caller can read an outage as 'anything goes'."""
    with pytest.raises(RestrictionUnknown):
        permits(PoolRestriction.unlabelled(), fx("magic"))
    with pytest.raises(RestrictionUnknown):
        permits(PoolRestriction.unlabelled(), fx())


def test_effects_fold_case_and_space():
    """kirby-api's ``_norm``: stripped, lower case, a space inside is a hyphen
    (``test_get_or_create_normalizes_slug``: "  Fire Heat  " is "fire-heat")."""
    assert SpecialEffect.of("  Fire  ") == SpecialEffect.of("fire")
    assert SpecialEffect.of("  Fire Heat  ") == SpecialEffect.of("fire-heat")
    assert SpecialEffect.of("fire \t heat").value == "fire-heat"
    assert SpecialEffect.of("Fire/Heat").value == "fire/heat"
    assert SpecialEffect.of("ICE").value == "ice"
    pool = PoolRestriction.limited_to(fx("Fire"))
    assert permits(pool, fx(" fire ")) is True


def test_a_blank_effect_is_refused():
    for blank in ("", "   ", "\t"):
        with pytest.raises(ValueError):
            SpecialEffect.of(blank)


def test_a_limited_pool_names_at_least_one_effect():
    with pytest.raises(ValueError):
        PoolRestriction.limited_to(frozenset())


def test_the_restriction_states_its_state_and_effects():
    from kirby_cost.builder.vpp_restriction import RestrictionState

    limited = PoolRestriction.limited_to(fx("ice", "fire"))
    assert limited.state is RestrictionState.LIMITED
    assert limited.effects == fx("fire", "ice")
    assert PoolRestriction.unrestricted().state is RestrictionState.UNRESTRICTED
    assert PoolRestriction.unrestricted().effects == frozenset()
    assert PoolRestriction.unlabelled().state is RestrictionState.UNLABELLED
    assert PoolRestriction.unlabelled().effects == frozenset()


def test_a_restriction_is_built_only_through_its_constructors():
    """An unrestricted pool holding effects, or a limited one holding none,
    is a contradiction the type refuses."""
    from kirby_cost.builder.vpp_restriction import RestrictionState

    with pytest.raises(ValueError):
        PoolRestriction(RestrictionState.UNRESTRICTED, fx("fire"))
    with pytest.raises(ValueError):
        PoolRestriction(RestrictionState.LIMITED, frozenset())
    with pytest.raises(TypeError):
        PoolRestriction(RestrictionState.LIMITED, frozenset({"fire"}))


def test_permits_takes_special_effects_not_strings():
    with pytest.raises(TypeError):
        permits(PoolRestriction.unrestricted(), frozenset({"fire"}))
