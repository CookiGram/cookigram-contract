import json
from pathlib import Path

from cookigram_contract import parse_recipe, validate_recipe
from cookigram_contract.contract import content_sha, validate_content, verify_output

ROOT = Path(__file__).parents[1]


def test_example_content_is_valid_and_hash_is_stable():
    content = ROOT / "examples" / "minimal-content"
    assert validate_content(content) == []
    assert content_sha(content) == content_sha(content)


def test_hash_changes_when_content_changes(tmp_path):
    (tmp_path / "recipes").mkdir()
    (tmp_path / "recipes" / "one.gram").write_text("---\ntitle: One\n---\n", encoding="utf-8")
    first = content_sha(tmp_path)
    (tmp_path / "recipes" / "one.gram").write_text("---\ntitle: Two\n---\n", encoding="utf-8")
    assert content_sha(tmp_path) != first


def test_verify_output_accepts_documented_minimum(tmp_path):
    for name in ("index.html", "manifest.webmanifest", "sw.js", "recipes.json", "sitemap.xml", "robots.txt", "feed.xml", ".nojekyll"):
        (tmp_path / name).write_text("", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    provenance = {"content_sha": "a" * 64, "core_sha": "abc", "built_at": "2026-09-05T12:00:00Z"}
    (tmp_path / "provenance.json").write_text(json.dumps(provenance), encoding="utf-8")
    assert verify_output(tmp_path) == []


def test_empty_content_requires_explicit_opt_in(tmp_path):
    assert validate_content(tmp_path)
    assert validate_content(tmp_path, allow_empty=True) == []


def test_parse_recipe_supports_explicit_step_ids_and_mentions():
    recipe = parse_recipe("""---
title: Test
portions: 2
prep_time: 1 min
total_time: 2 min
tags: [test]
source: test
author: Test
image: images/test.svg
image_credit: {author: Test, source: test, license: MIT}
scaling: {enabled: false}
---
[mix | Mélanger]
- Ajouter @tomate{200 g} et @sel{1 pincée}.
""")
    assert recipe.steps[0].id == "mix"
    assert recipe.steps[0].action == "Mélanger\nAjouter @tomate{200 g} et @sel{1 pincée}."
    assert [(item.name, item.quantity) for item in recipe.steps[0].ingredients] == [("tomate", "200 g"), ("sel", "1 pincée")]
    assert validate_recipe(recipe) == []


def test_validation_errors_are_stable_and_structural():
    errors = validate_recipe("---\ntitle:   \n---\n")
    assert [(error.code, error.path) for error in errors] == [
        ("field.required", "portions"),
        ("field.required", "prep_time"),
        ("field.required", "total_time"),
        ("field.required", "tags"),
        ("field.required", "source"),
        ("field.required", "author"),
        ("field.required", "image"),
        ("field.required", "image_credit"),
        ("field.required", "scaling"),
        ("field.type", "title"),
        ("field.type", "image_credit"),
        ("field.type", "scaling.enabled"),
        ("steps.empty", "steps"),
    ]


def _meal_recipe(meal: str) -> str:
    return """---
title: Meal
portions: 2
prep_time: 1 min
total_time: 2 min
tags: [test]
source: test
author: Test
image: images/test.svg
image_credit: {author: Test, source: test, license: MIT}
scaling: {enabled: false}
meal:
%s---
[step | Cook]
- Cook it.
""" % meal


def test_meal_composition_forms_and_absence_are_valid():
    assert validate_recipe(_meal_recipe("  completeness: invalid\n")) == []
    assert [(error.code, error.path) for error in validate_recipe(_meal_recipe("  completeness: invalid\n"), contract_version="1.1.0") if error.path.startswith("meal")] == [("invalid_value", "meal.completeness")]
    assert validate_recipe(_meal_recipe("  completeness: complete\n  role: main\n  needs: []\n"), contract_version="1.1.0") == []
    assert validate_recipe(_meal_recipe("  completeness: partial\n  role: sauce\n  needs: [vegetable]\n"), contract_version="1.1.0") == []
    assert validate_recipe(_meal_recipe("  completeness: component\n  role: starch\n"), contract_version="1.1.0") == []
    assert validate_recipe(_meal_recipe("  completeness: complete\n"), contract_version="1.1.0") == []
    assert validate_recipe(_meal_recipe("").replace("meal:\n---", "---"), contract_version="1.1.0") == []


def test_partial_requires_needs_when_pinned():
    errors = validate_recipe(_meal_recipe("  completeness: partial\n  role: sauce\n"), contract_version="1.1.0")
    assert [(error.code, error.path) for error in errors if error.path.startswith("meal")] == [("required", "meal.needs")]


def test_component_main_role_is_forbidden_when_pinned():
    errors = validate_recipe(_meal_recipe("  completeness: component\n  role: main\n"), contract_version="1.1.0")
    assert [(error.code, error.path) for error in errors if error.path.startswith("meal")] == [("forbidden", "meal.role")]


def test_meal_composition_rejects_structural_violations_with_stable_codes():
    errors = validate_recipe(_meal_recipe("  completeness: partial\n  needs: [main, sauce, sauce]\n  extra: true\n"), contract_version="1.1.0")
    assert sorted((error.code, error.path) for error in errors if error.path.startswith("meal")) == sorted([
        ("forbidden", "meal.extra"),
        ("required", "meal.role"),
        ("duplicate", "meal.needs"),
        ("forbidden", "meal.needs"),
    ])
    assert [(error.code, error.path) for error in validate_recipe(_meal_recipe("  completeness: component\n  role: starch\n  needs: [sauce]\n"), contract_version="1.1.0") if error.path.startswith("meal")] == [("forbidden", "meal.needs")]
    assert [(error.code, error.path) for error in validate_recipe(_meal_recipe("  completeness: complete\n  needs: [sauce]\n"), contract_version="1.1.0") if error.path.startswith("meal")] == [("forbidden", "meal.needs")]


def test_legacy_benefits_from_is_tolerated_and_other_unknown_fields_are_not():
    assert validate_recipe(_meal_recipe("  completeness: complete\n  benefits_from: {}\n"), contract_version="1.1.0") == []
    errors = validate_recipe(_meal_recipe("  completeness: complete\n  future: true\n"), contract_version="1.1.0")
    assert [(error.code, error.path) for error in errors if error.path.startswith("meal")] == [("forbidden", "meal.future")]


EMPTY_STEP_FIXTURES = ROOT / "tests" / "fixtures" / "empty-step"


def _empty_steps(path):
    return [(error.path, error.line) for error in validate_recipe(path) if error.code == "step.empty"]


def test_empty_steps_are_rejected_in_base_and_variant_fragments():
    # 1.2.0: a step needs an instruction. Comments (# lines) are not one; variant
    # fragments are checked one by one without being assembled with the base.
    assert _empty_steps(EMPTY_STEP_FIXTURES / "invalid-steps.gram") == [
        ("steps.prep", 22),
        ("steps.comment", 24),
        ("steps.serve", 29),
        ("variants.four.steps.bake", None),
        ("variants.four.steps.plate", None),
    ]


def test_steps_with_inline_text_bullets_body_or_parallel_operations_are_not_empty():
    path = EMPTY_STEP_FIXTURES / "valid-steps.gram"
    assert validate_recipe(path) == []
    recipe = parse_recipe(path)
    assert [step.id for step in recipe.steps] == ["prep", "cook", "mix", "together", "serve"]
    assert recipe.steps[1].action == "Cuire\nCuire doucement."


def test_empty_step_rule_applies_to_every_contract_version_and_to_the_cli(tmp_path, capsys):
    from cookigram_contract.cli import main

    invalid = EMPTY_STEP_FIXTURES / "invalid-steps.gram"
    for version in ("1.0.0", "1.1.0", "1.2.0"):
        assert len([e for e in validate_recipe(invalid, contract_version=version) if e.code == "step.empty"]) == 5
    content = tmp_path / "content"
    (content / "recipes").mkdir(parents=True)
    (content / ".gram").mkdir()
    for name in ("ingredients.yaml", "ingredient-provenance.yaml"):
        (content / ".gram" / name).write_text("ingredients: {}\n", encoding="utf-8")
    (content / "recipes" / "invalid.gram").write_bytes(invalid.read_bytes())
    assert main(["validate", str(content)]) == 1
    assert "step.empty" in capsys.readouterr().out


def test_meal_composition_stays_enabled_in_later_minor_versions():
    errors = validate_recipe(_meal_recipe("  completeness: invalid\n"), contract_version="1.2.0")
    assert [(error.code, error.path) for error in errors if error.path.startswith("meal")] == [("invalid_value", "meal.completeness")]
    assert validate_recipe(_meal_recipe("  completeness: invalid\n"), contract_version="1.0.0") == []


def test_empty_replacement_keeping_the_replaced_step_id_is_rejected(tmp_path):
    # Documented exception (CONTRACT.md 5.2): Core's ATOMIC_EMPTY_STEP skips variant
    # steps whose id exists in the base; the contract still rejects them when empty.
    source = (EMPTY_STEP_FIXTURES / "valid-steps.gram").read_text(encoding="utf-8")
    same_id = source.replace('cook: "[bake | Cuire au four]\\n- Enfourner."', 'cook: "[cook | Cuire]\\n"')
    assert same_id != source
    path = tmp_path / "same-id.gram"
    path.write_text(same_id, encoding="utf-8")
    assert _empty_steps(path) == [("variants.four.steps.cook", None)]
