from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class RecipeShare(Base):
    __tablename__ = "recipe_shares"
    __table_args__ = (
        Index(
            "idx_share_recipient",
            "shared_with_user_id",
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    recipe_id: Mapped[UUID] = mapped_column(
        ForeignKey("recipes.id"),
        index=True,
        nullable=False,
    )
    shared_by_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )
    shared_with_user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )
    permission: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # Relationships
    recipe: Mapped["Recipe"] = relationship(  # noqa: F821
        back_populates="shares",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return (
            f"<RecipeShare id={self.id} recipe_id={self.recipe_id} "
            f"shared_with={self.shared_with_user_id} permission={self.permission!r}>"
        )
