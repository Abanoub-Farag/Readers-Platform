from sqlalchemy.orm import DeclarativeBase
from app.modules.accounts.models import user, role, user_role, refresh_token


class Base(DeclarativeBase):
    pass