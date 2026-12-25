"""Opt-in proposed #495/#681 declaration profile, not a cooking/matching engine.

This helper deliberately does not run from the historical content validator.
It checks explicit recipe and variant declarations; it neither normalizes stored
metadata nor decides whether a recipe is executable with a person's devices.
"""

from pathlib import Path
from typing import Any

from .contract import Recipe, RecipeParseError, ValidationError, parse_recipe

# Closed candidate declaration vocabulary for the existing #495/#520 families
# plus the proposed NC701EU refinement. Values are compared case-insensitively
# on read; canonical writers can use the spellings documented by the catalogue.
FAMILY_MODELS = {
    "air_fryer": frozenset({"standard"}),
    "stand_mixer": frozenset({"standard"}),
    "rice_cooker": frozenset({"standard"}),
    "pizza_oven": frozenset({"standard", "ooni", "koda", "fyra", "karu", "roccbox", "gozney"}),
    "pressure_cooker": frozenset({"standard", "instant_pot", "cookeo"}),
    "four": frozenset({"standard", "chaleur-tournante", "convection"}),
    "blender": frozenset({"standard"}),
    "immersion_blender": frozenset({"standard"}),
    "food_processor": frozenset({"standard"}),
    "microwave": frozenset({"standard"}),
    "slow_cooker": frozenset({"standard"}),
    "barbecue": frozenset({"charcoal_kettle", "gas_grill"}),
    "plancha": frozenset({"standard"}),
    "thermomix": frozenset({"tm31", "tm5", "tm6", "tm7"}),
    "sous_vide": frozenset({"standard", "anova_precision_cooker"}),
    "stovetop": frozenset({"standard"}),
    "ice_cream_maker": frozenset({"standard", "ninja_swirl_nc701eu"}),
}
READ_ALIASES = {"oven": "four", "instant_pot": "pressure_cooker", "cookeo": "pressure_cooker"}


def _model_on_read(family: str, value: str) -> str:
    if family == "ice_cream_maker":
        # Explicit common ASCII declaration grammar: Python casefold()/strip()
        # may recognize characters that the runtime's lowercase/trim cannot.
        # Reject non-ASCII before folding and only trim shared ASCII whitespace.
        if not value.isascii():
            return ""
        return value.strip(" \t\r\n\f\v").lower().replace("-", "_")
    normalized = value.strip().casefold()
    if family in {"barbecue", "sous_vide"}:
        # Preserve #495 legacy read normalizations for the existing families.
        normalized = normalized.replace("-", "_")
    if family == "pressure_cooker" and normalized == "instant_pot_6qt":
        normalized = "instant_pot"
    return normalized


def _check_map(
    declarations: Any,
    path: str,
    *,
    legacy_variant_cookeo_true: bool,
    require_canonical_ice_cream_model: bool,
) -> list[ValidationError]:
    if not isinstance(declarations, dict):
        return [ValidationError("equipment.map_type", path, "must be an appliance mapping")]
    errors: list[ValidationError] = []
    for key, models in declarations.items():
        field = f"{path}.{key}"
        if not isinstance(key, str):
            errors.append(ValidationError("equipment.family_type", path, "appliance keys must be strings"))
            continue
        family = READ_ALIASES.get(key, key)
        if family not in FAMILY_MODELS:
            errors.append(ValidationError("equipment.unknown_family", field, "unknown appliance family"))
            continue
        # Narrow read-only compatibility with six pre-existing Cookeo method
        # declarations. This is NOT a generic boolean recipe/profile migration.
        if legacy_variant_cookeo_true and key == "cookeo" and models is True:
            continue
        if not isinstance(models, list) or not models:
            errors.append(ValidationError("equipment.models_type", field, "must be a non-empty list of model strings"))
            continue
        for index, model in enumerate(models):
            item_path = f"{field}.{index}"
            if not isinstance(model, str) or not model.strip():
                errors.append(ValidationError("equipment.model_type", item_path, "must be a non-empty model string"))
            else:
                normalized = _model_on_read(family, model)
                if normalized not in FAMILY_MODELS[family]:
                    errors.append(ValidationError("equipment.unknown_model", item_path, "unknown appliance model or capability"))
                elif family == "ice_cream_maker" and require_canonical_ice_cream_model and model != normalized:
                    errors.append(ValidationError("equipment.noncanonical_model", item_path, "use the canonical lowercase underscore model token"))
    return errors


def validate_declared_equipment(
    recipe: Recipe | str | Path,
    *,
    allow_legacy_variant_cookeo_true: bool = True,
    require_canonical_ice_cream_model: bool = False,
) -> list[ValidationError]:
    """Check only explicitly declared appliance maps in this proposed profile.

    An omitted map remains unspecified; an empty declared map is valid. A
    variant without a declaration inherits in Core; this helper does not resolve
    that inheritance, inspect steps, or infer any necessary device/model.
    `required_equipment` is descriptive and is intentionally not an appliance
    requirement. Unknown family/model and malformed declared maps fail closed.

    With the default *read compatibility* of this explicit helper, only
    `variants[].appliances: {cookeo: true}` has a narrow grandfathered shape.
    Pass `allow_legacy_variant_cookeo_true=False` for new writes/review. No
    recipe or profile is changed, and a person's device ownership is never
    inferred from a declaration. NC701EU ASCII case/hyphen spelling and common
    surrounding ASCII whitespace are recognized on read. Non-ASCII and other
    controls are not declaration aliases even if a consumer tolerates them.
    No brand or other-model alias is introduced. To review a new ice cream
    maker declaration, require_canonical_ice_cream_model=True rejects any
    noncanonical accepted spelling without rewriting the source. This remains
    separate from validate_recipe,
    validate_content and the CLI until a consumer chooses the new profile.
    """
    if type(allow_legacy_variant_cookeo_true) is not bool:
        raise ValueError("allow_legacy_variant_cookeo_true must be boolean")
    if type(require_canonical_ice_cream_model) is not bool:
        raise ValueError("require_canonical_ice_cream_model must be boolean")
    if not isinstance(recipe, Recipe):
        try:
            recipe = parse_recipe(recipe)
        except RecipeParseError as exc:
            return [exc.error]
    metadata = recipe.frontmatter
    errors: list[ValidationError] = []
    if "appliances" in metadata:
        errors.extend(
            _check_map(
                metadata["appliances"], "appliances",
                legacy_variant_cookeo_true=False,
                require_canonical_ice_cream_model=require_canonical_ice_cream_model,
            )
        )
    if "variants" not in metadata:
        return errors
    variants = metadata["variants"]
    if not isinstance(variants, list):
        errors.append(ValidationError("equipment.variants_type", "variants", "must be a list to review appliance declarations"))
        return errors
    for index, variant in enumerate(variants):
        if not isinstance(variant, dict):
            errors.append(ValidationError("equipment.variant_type", f"variants.{index}", "must be a mapping"))
            continue
        variant_id = variant.get("id")
        name = variant_id if isinstance(variant_id, str) and variant_id else str(index)
        if "appliances" in variant:
            errors.extend(
                _check_map(
                    variant["appliances"], f"variants.{name}.appliances",
                    legacy_variant_cookeo_true=allow_legacy_variant_cookeo_true,
                    require_canonical_ice_cream_model=require_canonical_ice_cream_model,
                )
            )
    return errors
