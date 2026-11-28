from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


MenuCategory = Literal["coffee", "cold_brews", "pastries", "breakfast"]


class MenuItemOut(BaseModel):
    id: int
    name: str
    description: str
    price: float
    category: MenuCategory
    image_url: str
    is_available: bool
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class SpecialOut(BaseModel):
    id: int
    name: str
    description: str
    price: float
    available_until: str
    image_url: str
    is_featured: bool
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class GalleryImageOut(BaseModel):
    id: int
    image_url: str
    alt_text: str
    category: str
    sort_order: int

    model_config = ConfigDict(from_attributes=True)


class ContactCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    message: str = Field(..., min_length=1, max_length=5000)

    @field_validator("name", "message")
    @classmethod
    def strip_and_require_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class NewsletterCreate(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class ActionResponse(BaseModel):
    success: bool
    message: str


class HealthResponse(BaseModel):
    status: str

