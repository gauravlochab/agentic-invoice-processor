"""
Authentication router - Login endpoint.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import verify_password, create_access_token
from app.db.models import User
from app.core.logging import get_logger

logger = get_logger(__name__)

router = APIRouter()


class LoginRequest(BaseModel):
    """Login request model."""
    email: str
    password: str


class LoginResponse(BaseModel):
    """Login response model."""
    access_token: str
    token_type: str = "bearer"
    user: dict


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    """
    Login endpoint - authenticate user and return JWT token.
    
    Request body:
    - email: User email
    - password: User password
    
    Returns:
    - access_token: JWT token for authentication
    - token_type: "bearer"
    - user: User info (id, email, name, role)
    """
    # Find user by email
    user = db.query(User).filter(User.email == request.email).first()
    
    if not user:
        logger.warning("login_failed_user_not_found", email=request.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Verify password
    if not verify_password(request.password, user.hashed_password):
        logger.warning("login_failed_wrong_password", email=request.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Create access token
    token = create_access_token({
        "sub": str(user.id),
        "role": user.role,
        "email": user.email
    })
    
    logger.info("user_logged_in", user_id=str(user.id), email=user.email, role=user.role)
    
    return LoginResponse(
        access_token=token,
        user={
            "id": str(user.id),
            "email": user.email,
            "name": user.name,
            "role": user.role
        }
    )


@router.post("/logout")
async def logout():
    """
    Logout endpoint (for completeness).
    
    Since JWT is stateless, actual logout happens on client side
    by removing the token from storage.
    """
    return {"message": "Logged out successfully"}
