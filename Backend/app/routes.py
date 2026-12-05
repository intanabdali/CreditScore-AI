from fastapi import APIRouter, HTTPException, Depends
import pymysql
import json


from app.schemas import CreditScoreInput
from app.preprocessing import preprocess_input
from app.model import rf_model, feature_columns, loan_types

from app.database import get_db_connection
from app.dependencies import get_current_user


router = APIRouter()


# ==========================================
# HOME
# ==========================================

@router.get("/")
def home():
    return {
        "message": "Credit Score Classification API is running!"
    }


# ==========================================
# CREDIT SCORE PREDICTION
# SAVE PREDICTION TO MYSQL DATABASE
# ==========================================

@router.post("/predict")
def predict_credit_score(
    data: CreditScoreInput,
    current_user: dict = Depends(get_current_user)
):

    connection = None

    try:
        # Get authenticated user ID
        user_id = current_user["id"]

        # Convert input into dictionary
        input_data = data.model_dump()

        # Preprocess input
        processed_data = preprocess_input(input_data)

        # Predict credit score
        prediction = rf_model.predict(processed_data)[0]

        # Get prediction probabilities
        probabilities = rf_model.predict_proba(processed_data)[0]

        probability_result = {
            str(label): round(float(probability) * 100, 2)
            for label, probability in zip(
                rf_model.classes_,
                probabilities
            )
        }

        # Connect to MySQL
        connection = get_db_connection()

        if connection is None:
            raise HTTPException(
                status_code=503,
                detail="Database connection failed."
            )

        # Save prediction to database
        with connection.cursor() as cursor:

            
            cursor.execute(
                """
                INSERT INTO predictions (
                    user_id,
                    customer_age,
                    annual_income,
                    monthly_salary,
                    credit_score,
                    good_probability,
                    standard_probability,
                    poor_probability,
                    input_data
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    int(data.Age),
                    float(data.Annual_Income),
                    float(data.Monthly_Inhand_Salary),
                    str(prediction),
                    probability_result.get("Good", 0),
                    probability_result.get("Standard", 0),
                    probability_result.get("Poor", 0),
                    json.dumps(input_data, ensure_ascii=False)
                )
            )


            prediction_id = cursor.lastrowid

            connection.commit()

        # Return prediction result
        return {
            "success": True,
            "message": "Prediction completed and saved successfully!",
            "prediction_id": prediction_id,
            "predicted_credit_score": str(prediction),
            "probabilities": probability_result
        }

    except HTTPException:
        if connection:
            connection.rollback()
        raise

    except Exception as e:
        if connection:
            connection.rollback()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        if connection:
            connection.close()


# ==========================================
# MODEL INFORMATION
# ==========================================

@router.get("/model-info")
def model_info():

    return {
        "model_name": "Random Forest Classifier",
        "total_features": len(feature_columns),
        "loan_types": loan_types,
        "classes": [
            str(label) for label in rf_model.classes_
        ]
    }




# ==========================================
# USER PREDICTION HISTORY
# ==========================================


@router.get("/predictions/history")
def get_prediction_history(
    current_user: dict = Depends(get_current_user)
):

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed."
        )

    try:
        with connection.cursor() as cursor:

            cursor.execute(
                """
                SELECT
                    id,
                    credit_score,
                    good_probability,
                    standard_probability,
                    poor_probability,
                    input_data,
                    created_at
                FROM predictions
                WHERE user_id = %s
                ORDER BY created_at DESC
                """,
                (current_user["id"],)
            )

            records = cursor.fetchall()

            history = []

            for record in records:

                probabilities = {
                    "Good": float(record["good_probability"] or 0),
                    "Standard": float(record["standard_probability"] or 0),
                    "Poor": float(record["poor_probability"] or 0)
                }

                # Get saved input data
                saved_input = record.get("input_data")

                if isinstance(saved_input, str):
                    saved_input = json.loads(saved_input)

                history.append({
                    "id": record["id"],
                    "input_data": saved_input,
                    "date": record["created_at"].strftime("%Y-%m-%d %H:%M"),
                    "score": record["credit_score"],
                    "probabilities": probabilities
                })

            return {
                "success": True,
                "total_records": len(history),
                "history": history
            }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        connection.close()



# ==========================================
# DELETE USER PREDICTION HISTORY
# ==========================================

@router.delete("/predictions/history")
def delete_prediction_history(
    current_user: dict = Depends(get_current_user)
):

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed."
        )

    try:
        with connection.cursor() as cursor:

            cursor.execute(
                """
                DELETE FROM predictions
                WHERE user_id = %s
                """,
                (current_user["id"],)
            )

            deleted_records = cursor.rowcount

            connection.commit()

            return {
                "success": True,
                "message": "Prediction history deleted successfully!",
                "deleted_records": deleted_records
            }

    except Exception as e:
        connection.rollback()

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        connection.close()
