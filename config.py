"""Central configuration for ESTATIQ."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Data
RAW_DATA_PATH = BASE_DIR / "data" / "house_data.csv"
CLEAN_DATA_PATH = BASE_DIR / "data" / "processed" / "clean_house_data.csv"

# Model artefacts
MODELS_DIR = BASE_DIR / "models"
BEST_MODEL_PATH = MODELS_DIR / "best_model.joblib"
ALL_MODELS_PATH = MODELS_DIR / "all_models.joblib"
METRICS_PATH = MODELS_DIR / "metrics.json"
METADATA_PATH = MODELS_DIR / "metadata.json"

# Features
NUMERIC_FEATURES = ["total_sqft", "bhk", "bath", "balcony"]
CATEGORICAL_FEATURES = ["location", "area_type", "availability_status"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = "price"  # in INR lakhs

# Cleaning rules (all documented in the cleaning report)
MIN_SQFT_PER_BHK = 300
MAX_SQFT = 10_000  # larger entries are mostly acre-sized plots, not houses
MAX_BATH_OVER_BHK = 2
MIN_LOCATION_ROWS_FOR_PPSF_FILTER = 10
IQR_MULTIPLIER = 1.5
RARE_LOCATION_THRESHOLD = 10  # locations with fewer rows are pooled as "infrequent"

# Training
RANDOM_STATE = 42
TEST_SIZE = 0.20
CV_FOLDS = 5
INTERVAL_COVERAGE = 0.80  # target coverage for the prediction interval
