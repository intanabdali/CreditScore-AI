import pickle
from pathlib import Path


# ML_Model folder location
MODEL_DIR = Path(__file__).resolve().parent.parent.parent / "ML_Model"


def load_pickle(filename):
    file_path = MODEL_DIR / filename

    with open(file_path, "rb") as file:
        return pickle.load(file)


# Load all trained ML artifacts
rf_model = load_pickle("random_forest_model.pkl")
encoder = load_pickle("encoder.pkl")
scaler = load_pickle("scaler.pkl")
feature_columns = load_pickle("feature_columns.pkl")
imputation_values = load_pickle("imputation_values.pkl")
loan_types = load_pickle("loan_types.pkl")
preprocessing_columns = load_pickle("preprocessing_columns.pkl")


print("All ML files loaded successfully!")
print("Total Features:", len(feature_columns))
print("Loan Types:", len(loan_types))