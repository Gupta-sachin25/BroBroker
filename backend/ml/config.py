"""Central paths and constants for the ML package (no secrets here)."""
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
DATA_DIR = ML_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
ARTIFACTS_DIR = ML_DIR / "artifacts"
REPORTS_DIR = ML_DIR / "reports"
LEGACY_DIR = ML_DIR / "legacy"

RAW_DATASET = RAW_DIR / "brokerzero_improved_v2.csv"
CLEAN_DATASET = PROCESSED_DIR / "brokerzero_clean_v3.csv.gz"
DATASET_REGISTRY = DATA_DIR / "dataset_registry.json"
SPLIT_FILE = PROCESSED_DIR / "split_v3.json"

LEGACY_MODEL = LEGACY_DIR / "brokerzero_final_model_v2.joblib"
LEGACY_CARD = LEGACY_DIR / "model_card.json"
DATA_SOURCES = LEGACY_DIR / "data_sources.json"

MODEL_REGISTRY = ARTIFACTS_DIR / "model_registry.json"
CURRENT_MODEL_FILE = ARTIFACTS_DIR / "brokerzero_model_v3.joblib"

RANDOM_STATE = 7
EARTH_R_KM = 6371.0

# Cleaning thresholds (documented in the data quality report)
MIN_SQFT, MAX_SQFT = 250, 10000
MIN_SQFT_PER_BHK = 150
MIN_PPSF, MAX_PPSF = 500, 100_000
COORD_MAX_KM_FROM_CITY = 50.0
COORD_MAX_KM_LARGE_REGION = 80.0          # Mumbai metropolitan region and similar spread-out labels
LARGE_REGIONS = {"Mumbai", "Maharashtra-other", "Delhi", "Gurgaon", "Noida", "Bangalore", "Pune"}
SHARED_POINT_MIN_LOCALITIES = 5           # a point shared by >= this many localities is a city-level geocode
OUTLIER_Z_CITY = 4.0                      # robust z (MAD) of log price/sqft within city
OUTLIER_Z_LOCALITY = 3.5                  # ... and within locality (when locality has >= 8 rows)
