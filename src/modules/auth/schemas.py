from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from src.modules.auth.models import Role

PASSWORD_MIN_LENGTH = 8

# bcrypt solo admite contraseñas de hasta 72 bytes
PASSWORD_MAX_BYTES = 72


class Credentials(BaseModel):
    """Email y contraseña. El rol nunca lo envía el cliente."""

    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN_LENGTH)

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value: str) -> str:
        # Evita que 'Ana@x.com' y 'ana@x.com' se registren como cuentas distintas
        return value.lower()

    @field_validator('password')
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode('utf-8')) > PASSWORD_MAX_BYTES:
            raise ValueError('La contraseña no puede superar los 72 bytes')
        return value


class RegisterRequest(Credentials):
    pass


class LoginRequest(Credentials):
    pass


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: Role
    created_at: datetime


class TokenRead(BaseModel):
    access_token: str
    token_type: str = 'bearer'
