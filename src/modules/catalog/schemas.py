from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Campos que son NOT NULL en la base: en un update parcial se pueden omitir,
# pero si el cliente los envía no pueden ser null
CATEGORY_REQUIRED_FIELDS = ('name',)
PRODUCT_REQUIRED_FIELDS = ('name', 'price', 'stock', 'category_id', 'is_active')


def _reject_none(value: object) -> object:
    if value is None:
        raise ValueError('Este campo no puede ser nulo')
    return value


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = None


class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = None

    _validate_required = field_validator(*CATEGORY_REQUIRED_FIELDS)(_reject_none)


class CategoryRead(CategoryCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ProductCreate(BaseModel):
    category_id: int = Field(gt=0)
    name: str = Field(min_length=3, max_length=255)
    description: str | None = None
    price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    stock: int = Field(default=0, ge=0)


class ProductUpdate(BaseModel):
    category_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=3, max_length=255)
    description: str | None = None
    price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    stock: int | None = Field(default=None, ge=0)
    is_active: bool | None = None

    _validate_required = field_validator(*PRODUCT_REQUIRED_FIELDS)(_reject_none)


class ProductRead(ProductCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
