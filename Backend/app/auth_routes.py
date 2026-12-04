from .schemas import UserRegister, UserLogin, UserProfileUpdate
from fastapi import (
    APIRouter,
    HTTPException,
    status,
    Depends
)
from fastapi.security import OAuth2PasswordRequestForm
import pymysql

from .database import get_db_connection
from .auth import hash_password, verify_password
from .schemas import UserRegister, UserLogin
from .security import create_access_token
from .dependencies import get_current_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# ==========================================
# USER REGISTRATION
# ==========================================

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(user: UserRegister):

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed."
        )

    try:
        with connection.cursor() as cursor:

            cursor.execute(
                "SELECT id FROM users WHERE email = %s",
                (str(user.email),)
            )

            if cursor.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="This email is already registered."
                )

            hashed_password = hash_password(user.password)

            cursor.execute(
                """
                INSERT INTO users
                (full_name, email, password_hash)
                VALUES (%s, %s, %s)
                """,
                (
                    user.full_name,
                    str(user.email),
                    hashed_password
                )
            )

            connection.commit()

            return {
                "success": True,
                "message": "Registration successful!",
                "user_id": cursor.lastrowid,
                "full_name": user.full_name,
                "email": str(user.email)
            }

    except HTTPException:
        raise

    except pymysql.MySQLError:
        connection.rollback()

        raise HTTPException(
            status_code=500,
            detail="Registration failed."
        )

    finally:
        connection.close()


# ==========================================
# USER LOGIN - SWAGGER OAUTH2 FORM
# ==========================================

@router.post("/login")
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends()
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
                SELECT id, full_name, email, password_hash
                FROM users
                WHERE email = %s
                """,
                (form_data.username,)
            )

            db_user = cursor.fetchone()

            if not db_user or not verify_password(
                form_data.password,
                db_user["password_hash"]
            ):
                raise HTTPException(
                    status_code=401,
                    detail="Invalid email or password."
                )

            access_token = create_access_token({
                "sub": str(db_user["id"])
            })

            return {
                "success": True,
                "message": "Login successful!",
                "access_token": access_token,
                "token_type": "bearer",
                "user": {
                    "id": db_user["id"],
                    "full_name": db_user["full_name"],
                    "email": db_user["email"]
                }
            }

    finally:
        connection.close()


# ==========================================
# USER LOGIN - JSON API FOR FRONTEND
# ==========================================

@router.post("/login-json")
def login_user_json(user: UserLogin):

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
                SELECT id, full_name, email, password_hash
                FROM users
                WHERE email = %s
                """,
                (str(user.email),)
            )

            db_user = cursor.fetchone()

            if not db_user or not verify_password(
                user.password,
                db_user["password_hash"]
            ):
                raise HTTPException(
                    status_code=401,
                    detail="Invalid email or password."
                )

            access_token = create_access_token({
                "sub": str(db_user["id"])
            })

            return {
                "success": True,
                "message": "Login successful!",
                "access_token": access_token,
                "token_type": "bearer",
                "user": {
                    "id": db_user["id"],
                    "full_name": db_user["full_name"],
                    "email": db_user["email"]
                }
            }

    finally:
        connection.close()


# ==========================================
# CURRENT USER PROFILE - PROTECTED API
# ==========================================

@router.get("/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user)
):

    return {
        "success": True,
        "user": current_user
    }



# ==========================================
# GET USER PROFILE FROM DATABASE
# ==========================================

@router.get("/profile")
def get_user_profile(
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
                    u.id,
                    u.full_name,
                    u.email,
                    cp.phone,
                    cp.date_of_birth,
                    cp.occupation,
                    cp.annual_income,
                    cp.monthly_salary,
                    cp.address,
                    cp.updated_at
                FROM users u
                LEFT JOIN customer_profiles cp
                    ON u.id = cp.user_id
                WHERE u.id = %s
                """,
                (current_user["id"],)
            )

            profile = cursor.fetchone()

            if profile is None:
                raise HTTPException(
                    status_code=404,
                    detail="User profile not found."
                )

            if profile["date_of_birth"]:
                profile["date_of_birth"] = (
                    profile["date_of_birth"].isoformat()
                )

            if profile["updated_at"]:
                profile["updated_at"] = (
                    profile["updated_at"].isoformat()
                )

            for field in ["annual_income", "monthly_salary"]:
                if profile[field] is not None:
                    profile[field] = float(profile[field])

            return {
                "success": True,
                "profile": profile
            }

    finally:
        connection.close()


# ==========================================
# UPDATE USER PROFILE - PROTECTED API
# ==========================================

@router.put("/profile")
def update_user_profile(
    profile: UserProfileUpdate,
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
                INSERT INTO customer_profiles
                (
                    user_id,
                    phone,
                    date_of_birth,
                    occupation,
                    annual_income,
                    monthly_salary,
                    address
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)

                ON DUPLICATE KEY UPDATE
                    phone = VALUES(phone),
                    date_of_birth = VALUES(date_of_birth),
                    occupation = VALUES(occupation),
                    annual_income = VALUES(annual_income),
                    monthly_salary = VALUES(monthly_salary),
                    address = VALUES(address)
                """,
                (
                    current_user["id"],
                    profile.phone,
                    profile.date_of_birth,
                    profile.occupation,
                    profile.annual_income,
                    profile.monthly_salary,
                    profile.address
                )
            )

            connection.commit()

            return {
                "success": True,
                "message": "Profile updated successfully!"
            }

    except pymysql.MySQLError:
        connection.rollback()

        raise HTTPException(
            status_code=500,
            detail="Profile update failed."
        )

    finally:
        connection.close()