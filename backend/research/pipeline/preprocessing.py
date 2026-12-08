from .contracts import CATEGORICAL, FLAGS, NUMERIC, PREDICTOR_NAMES, PipelineError
from .splitting import audit_features


def predictor_frame(records):
    """Build an unfitted numeric/categorical frame from the predictor-only export."""
    import numpy as np
    import pandas as pd

    for record in records:
        if audit_features(tuple(record)):
            raise PipelineError("The preprocessing input contains unapproved columns.")
    frame = pd.DataFrame.from_records(records, columns=PREDICTOR_NAMES)
    for field in (*NUMERIC, *FLAGS):
        frame[field] = pd.to_numeric(frame[field], errors="raise").astype(np.float64)
    return frame


def make_preprocessor():
    """Return a fresh transformer. Dataset preparation never calls fit."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    return ColumnTransformer(
        [
            (
                "numeric",
                make_pipeline(
                    SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler()
                ),
                list(NUMERIC),
            ),
            ("missing_flags", "passthrough", list(FLAGS)),
            ("categorical", OneHotEncoder(handle_unknown="ignore"), list(CATEGORICAL)),
        ],
        remainder="drop",
    )
