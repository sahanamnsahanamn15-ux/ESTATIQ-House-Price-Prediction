

"""Training, evaluation and model management for ESTATIQ.

Run from the project root:

    python -m src.train

Training workflow
-----------------
1. Loads and preprocesses the property dataset and generates a cleaning report.
2. Splits the dataset into training and independent test sets.
3. Trains Linear Regression, Decision Tree and Random Forest models.
4. Evaluates model performance using test metrics and five-fold cross-validation.
5. Selects the best-performing model based on mean cross-validated R².
6. Calibrates prediction intervals using out-of-fold training residuals and
   evaluates their actual coverage on the independent test set.
7. Calculates permutation-based feature importance for each model.
8. Saves trained models, evaluation metrics and dataset metadata for the web app.
"""

from __future__ import annotations

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler, TargetEncoder

import config


def build_preprocessor(scale_numeric: bool) -> ColumnTransformer:
    sqft_steps = [("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one"))]
    count_steps = [("impute", SimpleImputer(strategy="median"))]
    if scale_numeric:
        sqft_steps.append(("scale", StandardScaler()))
        count_steps.append(("scale", StandardScaler()))

    return ColumnTransformer(
        [
            ("sqft", Pipeline(sqft_steps), ["total_sqft"]),
            ("counts", Pipeline(count_steps), ["bhk", "bath", "balcony"]),
            ("location", TargetEncoder(target_type="continuous", smooth="auto",
                                       cv=KFold(5, shuffle=True, random_state=config.RANDOM_STATE)),
             ["location"]),
            ("category", OneHotEncoder(handle_unknown="ignore", sparse_output=False),
             ["area_type", "availability_status"]),
        ]
    )
