# Credit Score Classification API

A Machine Learning-based REST API for predicting credit scores using a Random Forest Classifier.

## Project Overview

This project uses a trained Random Forest model to classify a customer's credit score into three categories:

- Good
- Standard
- Poor

## Technologies Used

- Python
- FastAPI
- Scikit-learn
- Pandas
- NumPy
- Uvicorn

## Project Structure

```text
Backend/
│
├── app/
│   ├── __init__.py
│   ├── model.py
│   ├── preprocessing.py
│   ├── schemas.py
│   └── routes.py
│
├── tests/
│   ├── __init__.py
│   └── test_api.py
│
├── main.py
├── requirements.txt
└── README.md