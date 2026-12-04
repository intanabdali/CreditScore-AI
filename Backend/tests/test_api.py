from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


def test_home_endpoint():

    response = client.get("/")

    assert response.status_code == 200
    assert "message" in response.json()


def test_model_info_endpoint():

    response = client.get("/model-info")

    assert response.status_code == 200

    data = response.json()

    assert data["model_name"] == "Random Forest Classifier"
    assert data["total_features"] == 60
    assert len(data["loan_types"]) == 8
    assert "classes" in data


def test_prediction_endpoint():

    sample_data = {
        "Month": "January",
        "Age": 23,
        "Occupation": "Scientist",
        "Annual_Income": 19114.12,
        "Monthly_Inhand_Salary": 1824.84,
        "Num_Bank_Accounts": 3,
        "Num_Credit_Card": 4,
        "Interest_Rate": 3,
        "Num_of_Loan": 4,
        "Type_of_Loan": "Auto Loan, Credit-Builder Loan",
        "Delay_from_due_date": 3,
        "Num_of_Delayed_Payment": 7,
        "Changed_Credit_Limit": 11.27,
        "Num_Credit_Inquiries": 4,
        "Credit_Mix": "Good",
        "Outstanding_Debt": 809.98,
        "Credit_Utilization_Ratio": 26.82,
        "Credit_History_Age": "22 Years and 1 Months",
        "Payment_of_Min_Amount": "No",
        "Total_EMI_per_month": 49.57,
        "Amount_invested_monthly": 80.41,
        "Payment_Behaviour": "High_spent_Small_value_payments",
        "Monthly_Balance": 312.49
    }

    response = client.post(
        "/predict",
        json=sample_data
    )

    assert response.status_code == 200

    data = response.json()

    assert data["success"] is True

    assert data["predicted_credit_score"] in [
        "Good",
        "Poor",
        "Standard"
    ]

    assert "probabilities" in data

    assert set(data["probabilities"].keys()) == {
        "Good",
        "Poor",
        "Standard"
    }