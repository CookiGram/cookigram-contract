"""Reference tooling for the CookiGram content contract."""

from .contract import (
    IngredientMention,
    Recipe,
    RecipeParseError,
    RecipeStep,
    ValidationError,
    content_sha,
    parse_recipe,
    validate_content,
    validate_recipe,
    verify_output,
)

from .equipment import validate_declared_equipment

__version__ = "1.2.0"

__all__ = ["IngredientMention", "Recipe", "RecipeParseError", "RecipeStep", "ValidationError", "content_sha", "parse_recipe", "validate_content", "validate_recipe", "verify_output", "validate_declared_equipment"]
