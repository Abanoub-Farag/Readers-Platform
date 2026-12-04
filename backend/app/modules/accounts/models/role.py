from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.modules.accounts.models.user import User


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(
        primary_key=True, 
        nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(120), 
        nullable=False, 
        unique=True
    )

    users: Mapped[list["User"]] = relationship(
        secondary="user_role",
        back_populates="roles"
    )