from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Recipe(Base):
    __tablename__ = "recipes"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    ingredients: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    instructions: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    cuisine_type: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    prep_time_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    cook_time_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    servings: Mapped[int | None] = mapped_column(Integer, nullable=True)
    difficulty: Mapped[str | None] = mapped_column(String(10), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    public_link_token: Mapped[UUID | None] = mapped_column(unique=True, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    embedding_status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # TODO: search_vector tsvector column with GIN index will be added
    # in a manual Alembic migration using PostgreSQL-specific generated
    # column syntax and a trigger to keep it in sync with name/description/ingredients.

    # Relationships
    user: Mapped["User"] = relationship(  # noqa: F821
        back_populates="recipes",
        lazy="selectin",
    )
    tags: Mapped[list["RecipeTag"]] = relationship(  # noqa: F821
        back_populates="recipe",
        lazy="selectin",
    )
    shares: Mapped[list["RecipeShare"]] = relationship(  # noqa: F821
        back_populates="recipe",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Recipe id={self.id} name={self.name!r}>"
