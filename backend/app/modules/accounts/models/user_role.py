from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db.base import Base


class UserRole(Base):
    __tablename__ = "user_roles"

    __table_args__ = UniqueConstraint(
        ("user_id", "role_id")
    )

    id: Mapped[int] = mapped_column(primary_key=True, nullable=False)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    role_id: Mapped[int] = mapped_column(
        ForeignKey("roles.id"),
        nullable=False
    )