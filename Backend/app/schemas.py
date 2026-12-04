
from pydantic import BaseModel, EmailStr, Field


# ==========================================
# CREDIT SCORE PREDICTION INPUT
# ==========================================

class CreditScoreInput(BaseModel):
    Month: str
    Age: float
    Occupation: str
    Annual_Income: float
    Monthly_Inhand_Salary: float
    Num_Bank_Accounts: float
    Num_Credit_Card: float
    Interest_Rate: float
    Num_of_Loan: float
    Type_of_Loan: str
    Delay_from_due_date: float
    Num_of_Delayed_Payment: float
    Changed_Credit_Limit: float
    Num_Credit_Inquiries: float
    Credit_Mix: str
    Outstanding_Debt: float
    Credit_Utilization_Ratio: float
    Credit_History_Age: str
    Payment_of_Min_Amount: str
    Total_EMI_per_month: float
    Amount_invested_monthly: float
    Payment_Behaviour: str
    Monthly_Balance: float


# ==========================================
# USER REGISTRATION
# ==========================================

class UserRegister(BaseModel):
    full_name: str = Field(
        min_length=2,
        max_length=100
    )
    email: EmailStr
    password: str = Field(
        min_length=8,
        max_length=72
    )


# ==========================================
# USER LOGIN
# ==========================================

class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=1,
        max_length=72
    )




# ==========================================
# USER PROFILE UPDATE
# ==========================================

from datetime import date


class UserProfileUpdate(BaseModel):
    phone: str | None = Field(
        default=None,
        max_length=20
    )

    date_of_birth: date | None = None

    occupation: str | None = Field(
        default=None,
        max_length=100
    )

    annual_income: float | None = Field(
        default=None,
        ge=0
    )

    monthly_salary: float | None = Field(
        default=None,
        ge=0
    )

    address: str | None = Field(
        default=None,
        max_length=1000
    )