from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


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

    roles: Mapped[list["Role"]] = relationship(
        secondary="user_roles",
        back_populates="users"
    )