from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    # String de conexión con la base de datos
    database_url: str = 'postgresql+psycopg://username:password@localhost:5432/db_name'

    # Llave de firma de los JWT: obligatoria y sin valor por defecto, para que nunca
    # quede escrita en el código. Con HS256 se recomiendan al menos 32 caracteres.
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = 'HS256'
    jwt_expire_minutes: int = Field(default=60, gt=0)

    model_config = SettingsConfigDict(env_file='.env', extra='ignore')


settings = Settings()
