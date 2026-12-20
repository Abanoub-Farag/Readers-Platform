from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class RegisterRequest(BaseModel):
    email: EmailStr 
    first_name: str = Field(min_length=1, max_length=35)
    last_name: str = Field(min_length=1, max_length=35)
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class Refresh_Request(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str