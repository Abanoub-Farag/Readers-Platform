from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.status import HTTP_201_CREATED

from app.db.session import get_db
from app.modules.accounts.schemas.auth import RegisterRequest
from app.modules.accounts.services.auth import AuthService


router = APIRouter(
    prefix="/auth",
    tags=["Auth"]
)

def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(db)

@router.post('/register', status_code=HTTP_201_CREATED)
async def register(
    credentials: RegisterRequest,
    service: AuthService = Depends(get_auth_service)
):
    return await service.register(credentials)