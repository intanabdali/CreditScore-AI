import pandas as pd
import numpy as np
import re

from app.model import (
    encoder,
    scaler,
    feature_columns,
    imputation_values,
    loan_types,
    preprocessing_columns
)


def preprocess_input(input_data):

    # Convert input into DataFrame
    df = pd.DataFrame([input_data])

    # Numeric columns that may contain string values
    numeric_object_cols = [
        "Age",
        "Annual_Income",
        "Num_of_Loan",
        "Num_of_Delayed_Payment",
        "Changed_Credit_Limit",
        "Outstanding_Debt",
        "Amount_invested_monthly",
        "Monthly_Balance"
    ]

    # Handle invalid values
    df["Amount_invested_monthly"] = df[
        "Amount_invested_monthly"
    ].replace("__10000__", np.nan)

    df["Monthly_Balance"] = df[
        "Monthly_Balance"
    ].replace("__-333333333333333333333333333__", np.nan)

    # Clean numeric columns
    for col in numeric_object_cols:
        df[col] = (
            df[col]
            .astype(str)
            .str.replace("_", "", regex=False)
        )

        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Convert Credit History Age into months
    def convert_credit_history(value):

        if pd.isna(value):
            return np.nan

        match = re.search(
            r"(\d+)\s*Years?\s*(\d+)\s*Months?",
            str(value)
        )

        if match:
            years = int(match.group(1))
            months = int(match.group(2))
            return years * 12 + months

        return np.nan

    df["Credit_History_Age"] = df[
        "Credit_History_Age"
    ].apply(convert_credit_history)

    # Handle invalid Age
    df.loc[
        (df["Age"] < 0) | (df["Age"] > 100),
        "Age"
    ] = np.nan

    df["Age"] = df["Age"].fillna(
        imputation_values["age_median"]
    )

    # Handle invalid categorical values
    invalid_categories = {
        "Occupation": "_______",
        "Credit_Mix": "_",
        "Payment_Behaviour": "!@9#%8"
    }

    for col, invalid_value in invalid_categories.items():
        df[col] = df[col].replace(invalid_value, np.nan)

    # Impute numerical missing values
    for col, value in imputation_values["numerical"].items():

        if col in df.columns:
            df[col] = df[col].fillna(value)

    # Impute categorical missing values
    for col, value in imputation_values["categorical"].items():

        if col in df.columns:
            df[col] = df[col].fillna(value)

    # Handle remaining numerical missing values
    for col in preprocessing_columns["num_features"]:

        if col in df.columns:
            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            ).fillna(0)

    # Generate loan type binary features
    for loan in loan_types:

        column_name = (
            "Loan_" +
            loan.replace(" ", "_").replace("-", "_")
        )

        df[column_name] = df["Type_of_Loan"].apply(
            lambda x: int(
                loan in str(x) if pd.notna(x) else False
            )
        )

    # Remove original loan type column
    df.drop(columns=["Type_of_Loan"], inplace=True)

    # Encode categorical features
    categorical_cols = preprocessing_columns["categorical_cols"]

    encoded_array = encoder.transform(
        df[categorical_cols]
    )

    encoded_columns = encoder.get_feature_names_out(
        categorical_cols
    )

    encoded_df = pd.DataFrame(
        encoded_array,
        columns=encoded_columns,
        index=df.index
    )

    df.drop(columns=categorical_cols, inplace=True)

    df = pd.concat(
        [df, encoded_df],
        axis=1
    )

    # Scale numerical features
    num_features = preprocessing_columns["num_features"]

    df[num_features] = scaler.transform(
        df[num_features]
    )

    # Match the exact training feature order
    df = df.reindex(
        columns=feature_columns,
        fill_value=0
    )

    return df