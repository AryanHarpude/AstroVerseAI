
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ----------------------------------------
# CREATE / REGISTER USER
# ----------------------------------------
class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    location: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=8, max_length=72)


# ----------------------------------------
# UPDATE USER PROFILE
# Supports partial updates
# ----------------------------------------
class UserUpdate(BaseModel):
    full_name: str | None = Field(
        default=None, min_length=2, max_length=100
    )
    email: EmailStr | None = None
    location: str | None = Field(
        default=None, min_length=2, max_length=150
    )


# ----------------------------------------
# USER RESPONSE
# Password hash is never returned
# ----------------------------------------
class UserResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    location: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)