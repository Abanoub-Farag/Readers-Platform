from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base
from backend.app.modules.accounts.models.role import Role


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, nullable=False)

    first_name: Mapped[str] = mapped_column(
        String(35), 
        nullable=False
    )

    last_name: Mapped[str] = mapped_column(
        String(35), 
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(120), 
        unique=True, 
        index=True, 
        nullable=False
    )

    hashed_password: Mapped[str] = mapped_column(
        String(255), 
        nullable=False
    )

    rules: Mapped[list["Role"]] = relationship(
        secondary="user_role",
        back_populates="users"
    )