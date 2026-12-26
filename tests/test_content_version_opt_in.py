"""Corpus-level version selection preserves historical validation by default."""
from pathlib import Path

import pytest

from cookigram_contract import validate_content
from cookigram_contract.cli import main


def _content(root: Path, meal: str) -> Path:
    (root / "recipes").mkdir(parents=True)
    (root / ".gram").mkdir()
    for name in ("ingredients.yaml", "ingredient-provenance.yaml"):
        (root / ".gram" / name).write_text("ingredients: {}\n", encoding="utf-8")
    f = root / "recipes" / "recipe.gram"
    f.write_text(
        "---\ntitle: Fixture\nportions: 2\nprep_time: 1 min\ntotal_time: 2 min\n"
        "tags: [fixture]\nsource: fixture\nauthor: Fixture\nimage: images/fixture.svg\n"
        "image_credit: {author: Fixture, source: fixture, license: Test}\n"
        "scaling: {enabled: false}\n" + meal + "---\n[faire | Faire]\n- Faire.\n",
        encoding="utf-8",
    )
    return f


def _codes(errors):
    return [(e.code, e.path) for e in errors]


def test_default_and_positional_allow_empty_keep_historical_behavior(tmp_path):
    assert validate_content(tmp_path, True) == []
    p = _content(tmp_path / "content", "meal:\n  completeness: component\n  role: dip\n")
    root = p.parents[1]
    before = p.read_bytes()
    assert validate_content(root) == validate_content(root, contract_version="1.0.0") == []
    assert validate_content(root, False, contract_version="1.0.1") == []
    assert p.read_bytes() == before


@pytest.mark.parametrize("version", ["1.1.0", "1.2.0", "1.3.0"])
def test_explicit_known_1x_semantics_reject_existing_invalid_role(tmp_path, version):
    p = _content(tmp_path / "content", "meal:\n  completeness: component\n  role: dip\n")
    before = p.read_bytes()
    assert _codes(validate_content(p.parents[1], contract_version=version)) == [("invalid_value", "meal.role")]
    assert p.read_bytes() == before


@pytest.mark.parametrize("meal", ["", "meal:\n  completeness: complete\n  role: main\n"])
def test_absent_or_valid_meal_stays_valid_in_explicit_mode(tmp_path, meal):
    p = _content(tmp_path / "content", meal)
    assert validate_content(p.parents[1], contract_version="1.2.0") == []


def test_structure_check_independent_of_selected_version(tmp_path):
    p = _content(tmp_path / "content", "")
    p.write_text(p.read_text(encoding="utf-8").replace("- Faire.\n", "# comment only\n"), encoding="utf-8")
    for version in ("1.0.0", "1.2.0"):
        assert _codes(validate_content(p.parents[1], contract_version=version)) == [("step.empty", "steps.faire")]


@pytest.mark.parametrize("version", ["2.0.0", "1.2", "1.1.x", "01.2.0", "1.02.0", "1.2.0-rc", "", None, True])
def test_invalid_or_incompatible_explicit_versions_cannot_silently_opt_out(tmp_path, version):
    with pytest.raises(ValueError, match="concrete 1.x.y"):
        validate_content(tmp_path, True, contract_version=version)


def test_cli_default_and_explicit_version_have_expected_status(tmp_path, capsys):
    p = _content(tmp_path / "content", "meal:\n  completeness: component\n  role: condiment\n")
    root = str(p.parents[1])
    before = p.read_bytes()
    assert main(["validate", root]) == 0
    assert capsys.readouterr().out == "OK\n"
    assert main(["validate", root, "--contract-version", "1.2.0"]) == 1
    assert "ERROR: invalid_value meal.role" in capsys.readouterr().out
    assert p.read_bytes() == before


def test_cli_incompatible_version_is_usage_error(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["validate", str(tmp_path), "--allow-empty", "--contract-version", "2.0.0"])
    assert exc.value.code == 2
    assert "concrete 1.x.y" in capsys.readouterr().err
