from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class RecipeTag(Base):
    __tablename__ = "recipe_tags"
    __table_args__ = (
        UniqueConstraint("user_id", "recipe_id", "tag", name="uq_recipe_tags_user_recipe_tag"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )
    recipe_id: Mapped[UUID] = mapped_column(
        ForeignKey("recipes.id"),
        nullable=False,
    )
    tag: Mapped[str] = mapped_column(String(20), nullable=False)

    # Relationships
    recipe: Mapped["Recipe"] = relationship(  # noqa: F821
        back_populates="tags",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<RecipeTag user_id={self.user_id} recipe_id={self.recipe_id} tag={self.tag!r}>"
