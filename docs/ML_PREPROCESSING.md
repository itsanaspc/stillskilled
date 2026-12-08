# Preprocessing design

The optional Python 3.12 research dependencies are NumPy 2.2.6, pandas 2.3.3 and scikit-learn 1.7.2. Joblib is installed transitively by scikit-learn. The normal Django requirements do not include these packages.

```powershell
conda activate skillexpiry
python -m pip install --only-binary=:all: -r backend/requirements-ml.txt
python -m pip check
```

`predictor_frame` builds a typed frame only from the allowlisted columns. `make_preprocessor` returns a fresh, unfitted ColumnTransformer. Numeric inputs use median imputation with empty columns preserved, then standard scaling. Missingness flags pass through. Difficulty uses one-hot encoding with unknown categories ignored. The tests exercise an unseen category after fitting a transformer on the synthetic training partition only. Preparation saves the recipe as JSON and never fits it.

In Phase 6.3, fit the entire pipeline independently on each training partition or inner training fold. Transform validation and test with its already-fitted steps. Estimate medians, category vocabulary, scalers and any feature selection only from that training data. Review all-missing training columns and ensure the flags remain meaningful. [Scikit-learn guidance on preprocessing leakage](https://scikit-learn.org/stable/common_pitfalls.html)
