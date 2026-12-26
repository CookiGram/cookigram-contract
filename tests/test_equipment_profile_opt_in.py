"""Proposed #495/#681 explicit declarations, independent of the legacy gate."""
from copy import deepcopy

import pytest
import yaml

from cookigram_contract import parse_recipe, validate_declared_equipment, validate_recipe


BASE = {
    "title": "Fixture",
    "portions": 4,
    "prep_time": "1 min",
    "total_time": "2 min",
    "tags": ["test"],
    "source": "fixture",
    "author": "Fixture",
    "image": "images/test.svg",
    "image_credit": {"author": "Fixture", "source": "fixture", "license": "Test"},
    "scaling": {"enabled": False},
}


def _recipe(**kwargs):
    text = "---\n" + yaml.safe_dump({**BASE, **kwargs}, allow_unicode=True) + "---\n[faire | Faire]\n- Faire.\n"
    return parse_recipe(text)


def _errors(recipe, **kwargs):
    return [(e.code, e.path) for e in validate_declared_equipment(recipe, **kwargs)]


@pytest.mark.parametrize("metadata", [
    {},
    {"appliances": {}},
    {"required_equipment": ["Four", "Pot NC701EU", "Saladier"]},
    {"appliances": {"ice_cream_maker": ["standard"]}},
    {"appliances": {"ice_cream_maker": ["ninja_swirl_nc701eu"], "blender": ["standard"], "immersion_blender": ["standard"]}},
    {"appliances": {"four": ["standard", "chaleur-tournante"], "thermomix": ["TM31", "TM7"]}},
    {"appliances": {"oven": ["convection"], "instant_pot": ["instant_pot_6qt"], "cookeo": ["Cookeo"]}},
    {"appliances": {"barbecue": ["charcoal-kettle"], "sous_vide": ["anova-precision-cooker"]}},
    {"appliances": {"thermomix": ["TM5"]}, "variants": [{"id": "inherited"}, {"id": "no-machine", "appliances": {}}]},
    {"variants": [{"id": "swirl", "appliances": {"ice_cream_maker": ["ninja_swirl_nc701eu"]}}]},
])
def test_known_explicit_declarations_and_absence_are_accepted_without_mutation(metadata):
    recipe = _recipe(**metadata)
    before = deepcopy(recipe.frontmatter)
    assert _errors(recipe) == []
    assert recipe.frontmatter == before


@pytest.mark.parametrize("metadata,code,path", [
    ({"appliances": None}, "equipment.map_type", "appliances"),
    ({"appliances": True}, "equipment.map_type", "appliances"),
    ({"appliances": {"barbacue": ["standard"]}}, "equipment.unknown_family", "appliances.barbacue"),
    ({"appliances": {"pot_nc701eu": ["standard"]}}, "equipment.unknown_family", "appliances.pot_nc701eu"),
    ({"appliances": {"ice_cream_maker": ["generic"]}}, "equipment.unknown_model", "appliances.ice_cream_maker.0"),
    ({"appliances": {"ice_cream_maker": ["ninja_nc300"]}}, "equipment.unknown_model", "appliances.ice_cream_maker.0"),
    ({"appliances": {"barbecue": ["unknown"]}}, "equipment.unknown_model", "appliances.barbecue.0"),
    ({"appliances": {"ice_cream_maker": [42]}}, "equipment.model_type", "appliances.ice_cream_maker.0"),
    ({"appliances": {"ice_cream_maker": [" "]}}, "equipment.model_type", "appliances.ice_cream_maker.0"),
    ({"appliances": {"ice_cream_maker": "ninja_swirl_nc701eu"}}, "equipment.models_type", "appliances.ice_cream_maker"),
    ({"appliances": {"ice_cream_maker": []}}, "equipment.models_type", "appliances.ice_cream_maker"),
    ({"appliances": {"cookeo": True}}, "equipment.models_type", "appliances.cookeo"),
    ({"appliances": {"pressure_cooker": True}}, "equipment.models_type", "appliances.pressure_cooker"),
    ({"variants": "invalid"}, "equipment.variants_type", "variants"),
    ({"variants": [True]}, "equipment.variant_type", "variants.0"),
    ({"variants": [{"id": "bad", "appliances": {"four": True}}]}, "equipment.models_type", "variants.bad.appliances.four"),
    ({"variants": [{"id": "bad", "appliances": {"cookeo": False}}]}, "equipment.models_type", "variants.bad.appliances.cookeo"),
    ({"variants": [{"id": "bad", "appliances": {"sous_vide": True}}]}, "equipment.models_type", "variants.bad.appliances.sous_vide"),
    ({"variants": [{"id": "bad", "appliances": {"swirl": ["standard"]}}]}, "equipment.unknown_family", "variants.bad.appliances.swirl"),
    ({"variants": [{"id": "bad", "appliances": {"ice_cream_maker": ["unknown"]}}]}, "equipment.unknown_model", "variants.bad.appliances.ice_cream_maker.0"),
])
def test_unknown_or_malformed_declared_equipment_has_stable_diagnostics(metadata, code, path):
    assert _errors(_recipe(**metadata)) == [(code, path)]


def test_legacy_cookeo_true_is_only_a_variant_read_exception():
    recipe = _recipe(variants=[{"id": "cookeo", "appliances": {"cookeo": True}}])
    before = deepcopy(recipe.frontmatter)
    assert _errors(recipe) == []
    assert _errors(recipe, allow_legacy_variant_cookeo_true=False) == [
        ("equipment.models_type", "variants.cookeo.appliances.cookeo")
    ]
    assert recipe.frontmatter == before


def test_historical_validator_does_not_activate_new_profile():
    recipe = _recipe(appliances={"barbacue": ["standard"]})
    assert validate_recipe(recipe) == []
    assert _errors(recipe) == [("equipment.unknown_family", "appliances.barbacue")]


def test_compatibility_switch_must_be_boolean_not_truthy_text():
    recipe = _recipe(variants=[{"id": "cookeo", "appliances": {"cookeo": True}}])
    with pytest.raises(ValueError, match="must be boolean"):
        validate_declared_equipment(recipe, allow_legacy_variant_cookeo_true="false")


@pytest.mark.parametrize("alias", ["ninja-swirl-nc701eu", "NINJA-SWIRL-NC701EU", "NINJA_SWIRL_NC701EU", " ninja_swirl_nc701eu "])
@pytest.mark.parametrize("scope,path", [("base", "appliances.ice_cream_maker.0"), ("variant", "variants.swirl.appliances.ice_cream_maker.0")])
def test_exact_ice_cream_model_read_alias_but_canonical_new_write(alias, scope, path):
    value = {"ice_cream_maker": [alias]}
    recipe = _recipe(appliances=value) if scope == "base" else _recipe(variants=[{"id": "swirl", "appliances": value}])
    before = deepcopy(recipe.frontmatter)
    assert _errors(recipe) == []
    assert _errors(recipe, require_canonical_ice_cream_model=True) == [("equipment.noncanonical_model", path)]
    assert recipe.frontmatter == before


@pytest.mark.parametrize("token", ["standard", "ninja_swirl_nc701eu"])
def test_canonical_ice_cream_model_accepted_for_new_write(token):
    assert _errors(_recipe(appliances={"ice_cream_maker": [token]}), require_canonical_ice_cream_model=True) == []


@pytest.mark.parametrize("token", ["generic", "creami", "ninja_swirl", "ninja-swirl-nc702eu", "ninja_creami_nc300eu"])
def test_other_or_generic_profile_model_tokens_still_rejected_in_any_mode(token):
    recipe = _recipe(appliances={"ice_cream_maker": [token]})
    expected = [("equipment.unknown_model", "appliances.ice_cream_maker.0")]
    assert _errors(recipe) == expected
    assert _errors(recipe, require_canonical_ice_cream_model=True) == expected


def test_new_write_switch_strict_type_and_other_families_unchanged():
    recipe = _recipe(appliances={"barbecue": ["charcoal-kettle"], "thermomix": ["TM31"]})
    assert _errors(recipe, require_canonical_ice_cream_model=True) == []
    with pytest.raises(ValueError, match="must be boolean"):
        validate_declared_equipment(recipe, require_canonical_ice_cream_model="false")


# B3: explicit common ASCII declaration grammar, not persisted-profile rewrite.
@pytest.mark.parametrize("token", [
    "ninja_ſwirl_nc701eu", "NINJA-ſWIRL-NC701EU", "ſtandard",
    "\u0085ninja_swirl_nc701eu\u0085",  # NEL: Python strip accepts, JS trim rejects
    "\x1cninja_swirl_nc701eu\x1c",     # ASCII file separator: isascii alone insufficient
    "\x1dstandard\x1d", "\x1estandard\x1e", "\x1fstandard\x1f",
    "\u00a0standard\u00a0",          # NBSP: consumers tolerant, stricter declaration
    "\ufeffninja_swirl_nc701eu\ufeff",  # BOM: JS tolerant, stricter declaration
    "\x7fstandard\x7f", "\x00standard\x00",
    "ninja\u2010swirl\u2010nc701eu",  # no non-ASCII hyphen alias
    "ｓtandard", "ninja_swi rl_nc701eu",
])
@pytest.mark.parametrize("scope,path", [("base", "appliances.ice_cream_maker.0"), ("variant", "variants.swirl.appliances.ice_cream_maker.0")])
def test_ice_cream_model_read_requires_common_ascii_grammar(token, scope, path):
    # Use escaped YAML scalar, so even controls/NEL survive exact parser roundtrip.
    raw = {"ice_cream_maker": [token]}
    metadata = {"appliances": raw} if scope == "base" else {"variants": [{"id": "swirl", "appliances": raw}]}
    text = "---\n" + yaml.safe_dump({**BASE, **metadata}, allow_unicode=False) + "---\n[faire | Faire]\n- Faire.\n"
    recipe = parse_recipe(text)
    actual = recipe.frontmatter["appliances"] if scope == "base" else recipe.frontmatter["variants"][0]["appliances"]
    assert actual == raw
    before = deepcopy(recipe.frontmatter)
    expected = [("equipment.unknown_model", path)]
    assert _errors(recipe) == expected
    assert _errors(recipe, require_canonical_ice_cream_model=True) == expected
    assert recipe.frontmatter == before


@pytest.mark.parametrize("token", [" \t\r\n\f\vSTANDARD\v\f\n\r\t ", "\tNINJA-SWIRL-NC701EU\r\n", "\fstandard\v", "\rNINJA_SWIRL_NC701EU\t"])
@pytest.mark.parametrize("scope,path", [("base", "appliances.ice_cream_maker.0"), ("variant", "variants.swirl.appliances.ice_cream_maker.0")])
def test_ice_cream_model_common_ascii_whitespace_is_compatible_read_only(token, scope, path):
    raw = {"ice_cream_maker": [token]}
    metadata = {"appliances": raw} if scope == "base" else {"variants": [{"id": "swirl", "appliances": raw}]}
    recipe = parse_recipe("---\n" + yaml.safe_dump({**BASE, **metadata}, allow_unicode=False) + "---\n[faire | Faire]\n- Faire.\n")
    actual = recipe.frontmatter["appliances"] if scope == "base" else recipe.frontmatter["variants"][0]["appliances"]
    assert actual == raw
    assert _errors(recipe) == []
    assert _errors(recipe, require_canonical_ice_cream_model=True) == [("equipment.noncanonical_model", path)]


def test_ice_cream_grammar_isolated_from_legacy_casefold_and_cookeo_read_exception():
    # Other family behavior is intentionally unchanged, not a normative endorsement.
    recipe = _recipe(appliances={"sous_vide": ["\u00a0ſtandard\u00a0"], "barbecue": ["charcoal-kettle"]},
                     variants=[{"id": "legacy", "appliances": {"cookeo": True}}])
    assert _errors(recipe) == []
    assert _errors(recipe, require_canonical_ice_cream_model=True) == []
    assert _errors(recipe, allow_legacy_variant_cookeo_true=False) == [("equipment.models_type", "variants.legacy.appliances.cookeo")]
