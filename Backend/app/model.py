import pickle
from pathlib import Path

from huggingface_hub import hf_hub_download


# ML_Model folder location
MODEL_DIR = Path(__file__).resolve().parent.parent.parent / "ML_Model"
HF_MODEL_REPO = "abdali123/creditscore-ai-model"
HF_MODEL_FILENAME = "random_forest_model.pkl"


def load_pickle(filename):
    file_path = MODEL_DIR / filename

    with open(file_path, "rb") as file:
        return pickle.load(file)


def load_random_forest_model():
    # Prefer the local artifact for development; download it for cloud deployment.
    local_model_path = MODEL_DIR / HF_MODEL_FILENAME

    if local_model_path.exists():
        model_path = local_model_path
    else:
        model_path = hf_hub_download(
            repo_id=HF_MODEL_REPO,
            filename=HF_MODEL_FILENAME,
            repo_type="model",
        )

    with open(model_path, "rb") as file:
        return pickle.load(file)


# Load all trained ML artifacts
rf_model = load_random_forest_model()
encoder = load_pickle("encoder.pkl")
scaler = load_pickle("scaler.pkl")
feature_columns = load_pickle("feature_columns.pkl")
imputation_values = load_pickle("imputation_values.pkl")
loan_types = load_pickle("loan_types.pkl")
preprocessing_columns = load_pickle("preprocessing_columns.pkl")


print("All ML files loaded successfully!")
print("Total Features:", len(feature_columns))
print("Loan Types:", len(loan_types))