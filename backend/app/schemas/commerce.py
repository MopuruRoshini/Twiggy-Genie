from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DishOut(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: Optional[str] = None
    restaurant_city: Optional[str] = None
    restaurant_is_open: Optional[bool] = None
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: Optional[List[str]]
    price: int
    prep_minutes: int
    rating: float
    is_available: bool
    category: Optional[str] = None
    image_url: Optional[str] = None
    eta_minutes: Optional[int] = None
    diet_compatible: Optional[bool] = None
    allergen_safe: Optional[bool] = None


class RestaurantOut(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    untrusted_content_warning: bool = False
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    price_range_label: str
    image_url: Optional[str] = None
    eta_minutes: Optional[int] = None
    distance_km: Optional[float] = None
    avg_prep_minutes: Optional[int] = None
    dish_count: Optional[int] = None
    has_veg: bool = True
    has_jain: bool = False
    is_favorite: bool = False


class MenuResponse(BaseModel):
    restaurant: RestaurantOut
    categories: Dict[str, List[DishOut]]
    dishes: List[DishOut]
    total_dishes: int


class CartItemAddRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class CartItemOut(BaseModel):
    dish_id: str
    dish_name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: Optional[List[str]]
    quantity: int
    unit_price: int
    line_total: int
    prep_minutes: int
    image_url: Optional[str] = None


class CartOut(BaseModel):
    cart_id: str
    restaurant_id: Optional[str] = None
    restaurant_name: Optional[str] = None
    restaurant_is_open: Optional[bool] = None
    restaurant_city: Optional[str] = None
    address_id: Optional[str] = None
    version: int
    items: List[CartItemOut]
    item_count: int
    subtotal: int
    delivery_fee: int
    platform_fee: int
    tax: int
    total_amount: int
    eta_minutes: Optional[int] = None
    prep_minutes: Optional[int] = None
    travel_minutes: Optional[int] = None
    distance_km: Optional[float] = None
    requires_high_value_confirm: bool = False


class OrderPreviewRequest(BaseModel):
    address_id: Optional[str] = None
    notes: Optional[str] = Field(default=None, max_length=300)


class OrderPreviewOut(BaseModel):
    confirmation_id: str
    expires_at: datetime
    restaurant_id: str
    restaurant_name: str
    items: List[CartItemOut]
    subtotal: int
    delivery_fee: int
    platform_fee: int
    tax: int
    total_amount: int
    eta_minutes: int
    prep_minutes: int
    travel_minutes: int
    distance_km: float
    delivery_address: Dict[str, Any]
    requires_high_value_confirm: bool
    high_value_warning: Optional[str] = None
    budget_warning: Optional[str] = None
    user_approved_at: Optional[datetime] = None
    high_value_approved_at: Optional[datetime] = None


class ApproveOrderRequest(BaseModel):
    high_value_approved: bool = False


class ApproveOrderResponse(BaseModel):
    confirmation_id: str
    approved: bool
    user_approved: bool
    user_approved_at: Optional[datetime] = None
    requires_high_value_confirm: bool
    high_value_approved: bool
    high_value_approved_at: Optional[datetime] = None
    expires_at: datetime
    total_amount: int
    high_value_warning: Optional[str] = None


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=8, max_length=64)
    high_value_confirm: bool = False
    notes: Optional[str] = Field(default=None, max_length=300)


class CancelOrderRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=250)


class OrderStatusEventOut(BaseModel):
    status: str
    note: Optional[str] = None
    created_at: datetime


class OrderItemOut(BaseModel):
    dish_id: str
    dish_name: str
    veg_type: str
    quantity: int
    unit_price: int
    line_total: int


class OrderOut(BaseModel):
    id: str
    user_id: str
    restaurant_id: str
    restaurant_name: str
    restaurant_city: str
    restaurant_image_url: Optional[str] = None
    status: str
    subtotal: int
    delivery_fee: int
    platform_fee: int
    tax: int
    total_amount: int
    eta_minutes: int
    prep_minutes: int
    travel_minutes: int
    distance_km: float
    delivery_address_snapshot: Dict[str, Any]
    notes: Optional[str] = None
    cancelled_reason: Optional[str] = None
    can_cancel: bool
    items: List[OrderItemOut]
    status_history: List[OrderStatusEventOut]
    created_at: datetime
    updated_at: datetime


class StatsOut(BaseModel):
    restaurants_count: int
    open_restaurants_count: int
    dishes_count: int
    cities_count: int
    cities: List[str]
    cuisines: List[str]
    average_rating: float
    veg_dishes_count: int
    jain_dishes_count: int
