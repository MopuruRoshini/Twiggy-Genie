"""
Exact required evaluation token endpoint:
    POST /api/eval/token

Creates a fresh isolated user with the requested dietary/allergen/city/budget profile
and returns:
    { "token": "..." }

The returned token works directly as the Bearer token for /mcp and all REST endpoints.
"""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse
from app.security.auth import create_access_token
from app.services.commerce import CommerceError, create_user_account

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


@router.post("/token", response_model=EvalTokenResponse)
def issue_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    suffix = secrets.token_hex(6)
    email = f"eval-{suffix}@twiggy-genie.local"
    raw_password = secrets.token_urlsafe(24)

    try:
        user = create_user_account(
            db,
            email=email,
            password=raw_password,
            full_name=f"Eval User {suffix[:4].upper()}",
            city=payload.city,
            diet=payload.diet,
            allergens=payload.allergens,
            default_budget=payload.budget,
            is_eval_user=True,
        )
    except CommerceError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})

    token = create_access_token(
        user.id,
        user.email,
        expires_minutes=settings.eval_token_expire_minutes,
        extra_claims={"eval": True, "diet": payload.diet, "city": payload.city},
    )
    return EvalTokenResponse(token=token)
