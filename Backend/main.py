
from fastapi import FastAPI

from app.routes import router
from app.auth_routes import router as auth_router


app = FastAPI(
    title="Credit Score Classification API",
    description="Machine Learning API for Credit Score Prediction and User Authentication",
    version="1.0.0"
)


# Register Credit Score Prediction Routes
app.include_router(router)

# Register Authentication Routes
app.include_router(auth_router)


@app.get("/")
def home():
    return {
        "success": True,
        "message": "Credit Score Classification API is Running!"
    }
