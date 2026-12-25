# Proposed opt-in appliance declaration profile (#495/#520/#681)

**Private review proposal, not an adopted normative contract or published
version.** This isolated helper validates the form and vocabulary of explicitly
declared appliance maps. It does not activate a new policy in the generic
1.x validator, change `CONTRACT.md`, alter recipes, or replace the Core
matching engine. No version bump, pin change, catalogue migration, or device
compatibility approval is implied.

`validate_declared_equipment(recipe)` validates the optional root and variant
`appliances` declarations. Missing map remains unspecified (Core inherits a
missing variant map); an explicit empty map is valid. `required_equipment`
remains descriptive. Input is never changed; no device is inferred from free
text, ingredients, ownership or appliance names. Unknown family/model, non-map,
non-list/empty list, and non-string/empty model in a declared map fail closed
with stable `equipment.*` diagnostics and field paths. Legacy key forms
`oven`, `instant_pot` and `cookeo`, model casing, and explicitly documented
legacy model spellings are accepted on read without rewriting source IDs.
The only shape exception is the observed legacy *variant* `cookeo: true`
(compatibility helper default); `allow_legacy_variant_cookeo_true=False` is
available for review of new writes. This does not reinterpret any boolean
**user profile**, nor permit other boolean recipe declarations, nor migrate
legacy files. The six old variants need an explicit separate decision before a
strict gate.

The candidate vocabulary reuses the established catalogue families #495/#520
and adds only `ice_cream_maker` with `standard` (generic) or
`ninja_swirl_nc701eu` (specific). The proposed read grammar for this family
accepts only ASCII model spellings: trim common ASCII whitespace (space, tab,
CR, LF, form feed, vertical tab), lowercase ASCII letters, and normalize ASCII
hyphens to underscores; then require exactly one of the two known tokens. This
is not a new brand/model alias. Unicode confusables, NEL, NBSP, BOM and other
controls (including ASCII file/group/record/unit separators) are rejected as
recipe declarations. This is intentionally a fail-closed subset of both the
#681 catalogue reference and Core #466 runtime, which differ on some Unicode
whitespace and may tolerate NBSP/BOM; the helper does not promise identical
acceptance for exotic spellings, only that it never accepts an unsupported
model token in this grammar. Runtime/profile normalization and other families
are unchanged; consumer convergence, if desired, is separate work.
Generic-profile tokens or other models remain invalid recipe requirements.
Canonical new writes use
lowercase `standard` or `ninja_swirl_nc701eu`; the explicit review flag
`require_canonical_ice_cream_model=True` rejects noncanonical spellings
without changing bytes. This flag is independent of the legacy Cookeo read
exception. The helper checks names, not runtime matching:
Core #466 remains responsible for ensuring generic/absent/other-model profile
never satisfies a specific NC701EU requirement; specific model may satisfy a
genuinely generic recipe, and blender/mixeur and recipe-method alternatives
remain OR where previously specified. No new maker or accessory inferred from
labels. No source body scanning; a missing appliance which the method actually
needs still requires culinary/metadata review. Profile storage, timer and UI
migration are not part of this helper.

Explicit Python use (does not change ordinary `validate_recipe`/CLI):

```python
from cookigram_contract import validate_declared_equipment
errors = validate_declared_equipment(recipe)
# For a reviewed new write, not blanket retroactive migration:
strict_errors = validate_declared_equipment(
    recipe,
    allow_legacy_variant_cookeo_true=False,
    require_canonical_ice_cream_model=True,
)
```

Before adoption: coordinate the canonical catalogue equipment table/reference
fixtures with #466 and this profile, verify actual checker/matching producer and
consumers against a shared fixture suite, audit older declarations, preserve
recipe and stored user identities, and obtain owner approval. Do not select or
activate a new Contract version solely because these files exist. The profile
can be considered as an additive opt-in rule if the old acceptance surface
remains unchanged; incompatible mandatory semantics require separate
compatibility planning and a version decision. This prototype does not
introduce a normative 1.x/2.x capability negotiation scheme.
