import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import Address, User
from app.schemas.auth import (
    AddressCreate,
    AddressOut,
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    PreferencesOut,
    PreferencesUpdate,
    ProfileOut,
    ProfileUpdate,
    ResetPasswordRequest,
    ResetPasswordResponse,
    SignupRequest,
    UserOut,
    VerifyResetOtpRequest,
    VerifyResetOtpResponse,
)
from app.security.auth import create_access_token, get_current_user, verify_password
from app.services.commerce import CommerceError, create_user_account, ensure_user_records
from app.services.eta import city_default_coords
from app.services.password_reset import (
    request_password_reset_otp,
    reset_password_with_token,
    verify_reset_otp,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _serialize_user(db: Session, user: User) -> UserOut:
    profile, prefs, _ = ensure_user_records(db, user)
    addresses = (
        db.query(Address)
        .filter(Address.user_id == user.id)
        .order_by(Address.is_default.desc(), Address.created_at.desc())
        .all()
    )
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_eval_user=user.is_eval_user,
        profile=ProfileOut.model_validate(profile),
        preferences=PreferencesOut.model_validate(prefs),
        addresses=[AddressOut.model_validate(a) for a in addresses],
        created_at=user.created_at,
    )


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    try:
        user = create_user_account(
            db,
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            city=payload.city,
            diet=payload.diet,
            allergens=payload.allergens,
            default_budget=payload.default_budget,
        )
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})
    token = create_access_token(user.id, user.email, token_version=user.token_version)
    return AuthResponse(token=token, user=_serialize_user(db, user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower(), User.is_active.is_(True)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_CREDENTIALS", "message": "Invalid email or password."},
        )
    token = create_access_token(user.id, user.email, token_version=user.token_version)
    return AuthResponse(token=token, user=_serialize_user(db, user))


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    forwarded = request.headers.get("x-forwarded-for", "")
    client_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "")
    try:
        res = request_password_reset_otp(db, email=str(payload.email), client_ip=client_ip)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})
    return ForgotPasswordResponse(**res)


@router.post("/verify-reset-otp", response_model=VerifyResetOtpResponse)
def verify_otp_endpoint(payload: VerifyResetOtpRequest, db: Session = Depends(get_db)):
    try:
        res = verify_reset_otp(db, email=str(payload.email), otp=payload.otp)
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})
    return VerifyResetOtpResponse(**res)


@router.post("/reset-password", response_model=ResetPasswordResponse)
def reset_password_endpoint(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    try:
        res = reset_password_with_token(
            db,
            reset_token=payload.reset_token,
            new_password=payload.new_password,
            confirm_password=payload.confirm_password,
        )
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})
    return ResetPasswordResponse(**res)


@router.post("/logout")
def logout():
    return {"message": "Signed out successfully. Please discard your client token."}


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user(db, user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, _, _ = ensure_user_records(db, user)
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        profile.phone = payload.phone.strip() or None
    if payload.city is not None:
        profile.city = payload.city.strip()
    if payload.diet is not None:
        profile.diet = payload.diet
    if payload.allergens is not None:
        profile.allergens = payload.allergens
    if payload.default_budget is not None:
        profile.default_budget = payload.default_budget
    db.commit()
    db.refresh(user)
    return _serialize_user(db, user)


@router.put("/preferences", response_model=UserOut)
def update_preferences(
    payload: PreferencesUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, prefs, _ = ensure_user_records(db, user)
    if payload.preferred_cuisines is not None:
        prefs.preferred_cuisines = [c.strip() for c in payload.preferred_cuisines if c.strip()]
    if payload.max_spice_level is not None:
        prefs.max_spice_level = payload.max_spice_level
    if payload.max_delivery_minutes is not None:
        prefs.max_delivery_minutes = payload.max_delivery_minutes
    if payload.avoid_ingredients is not None:
        prefs.avoid_ingredients = [x.strip() for x in payload.avoid_ingredients if x.strip()]
    if payload.notes is not None:
        prefs.notes = payload.notes.strip() or None
    if payload.theme is not None:
        prefs.theme = payload.theme
    db.commit()
    db.refresh(user)
    return _serialize_user(db, user)


@router.get("/addresses", response_model=list[AddressOut])
def list_addresses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(Address)
        .filter(Address.user_id == user.id)
        .order_by(Address.is_default.desc(), Address.created_at.desc())
        .all()
    )


@router.post("/addresses", response_model=AddressOut, status_code=status.HTTP_201_CREATED)
def add_address(
    payload: AddressCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.is_default:
        db.query(Address).filter(Address.user_id == user.id).update({"is_default": False})

    lat = payload.lat
    lng = payload.lng
    if lat is None or lng is None:
        lat, lng = city_default_coords(payload.city)

    has_existing = db.query(Address).filter(Address.user_id == user.id).count() > 0
    addr = Address(
        id=str(uuid.uuid4()),
        user_id=user.id,
        label=payload.label.strip(),
        line1=payload.line1.strip(),
        line2=payload.line2.strip() if payload.line2 else None,
        city=payload.city.strip(),
        pincode=payload.pincode.strip() if payload.pincode else None,
        lat=float(lat),
        lng=float(lng),
        is_default=payload.is_default or not has_existing,
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return addr


@router.put("/addresses/{address_id}/default", response_model=AddressOut)
def set_default_address(
    address_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    addr = db.query(Address).filter(Address.id == address_id, Address.user_id == user.id).first()
    if not addr:
        raise HTTPException(status_code=404, detail={"code": "ADDRESS_NOT_FOUND", "message": "Address not found."})
    db.query(Address).filter(Address.user_id == user.id).update({"is_default": False})
    addr.is_default = True
    db.commit()
    db.refresh(addr)
    return addr


@router.delete("/addresses/{address_id}")
def delete_address(
    address_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    addr = db.query(Address).filter(Address.id == address_id, Address.user_id == user.id).first()
    if not addr:
        raise HTTPException(status_code=404, detail={"code": "ADDRESS_NOT_FOUND", "message": "Address not found."})
    was_default = addr.is_default
    db.delete(addr)
    db.flush()
    if was_default:
        nxt = db.query(Address).filter(Address.user_id == user.id).order_by(Address.created_at.desc()).first()
        if nxt:
            nxt.is_default = True
    db.commit()
    return {"deleted": True, "id": address_id}
