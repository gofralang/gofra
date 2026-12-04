"""Some hardcoded feature flags that is not yet in the language but something like an proposal.

They may break existing code or be buggy, so they are separate into flags
You can enable them to try or to develop.
"""

# Will allow `import` statement?
FEATURE_ALLOW_MODULES = False

# Will allow `[]T` syntax?
FEATURE_ALLOW_SLICES = False

# Infer from literal 100 as I8, not I64
FEATURE_BEST_FITTING_NUMBER_INFERENCE = False
