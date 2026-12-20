"""ORM-карта таблиц SunTouch. Домен остается небольшим: карточка — главный объект."""

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ContactRow(Base):
    __tablename__ = "contacts"
    __table_args__ = (
        CheckConstraint("length(trim(name)) BETWEEN 1 AND 80", name="contact_name_length"),
        CheckConstraint("favorite IN (0, 1)", name="contact_favorite_boolean"),
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    phone: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    circle: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    photo: Mapped[str | None] = mapped_column(Text)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    favorite: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    photo_asset: Mapped["PhotoRow | None"] = relationship(
        back_populates="contact", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )
    interactions: Mapped[list["InteractionRow"]] = relationship(
        back_populates="contact", cascade="all, delete-orphan", passive_deletes=True
    )
    reminders: Mapped[list["ReminderRow"]] = relationship(
        back_populates="contact", cascade="all, delete-orphan", passive_deletes=True
    )
    links_as_a: Mapped[list["LinkRow"]] = relationship(
        foreign_keys="LinkRow.a", back_populates="left_contact",
        cascade="all, delete-orphan", passive_deletes=True,
    )
    links_as_b: Mapped[list["LinkRow"]] = relationship(
        foreign_keys="LinkRow.b", back_populates="right_contact",
        cascade="all, delete-orphan", passive_deletes=True,
    )


class PhotoRow(Base):
    __tablename__ = "photos"

    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), primary_key=True
    )
    jpeg: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    contact: Mapped[ContactRow] = relationship(back_populates="photo_asset")


class InteractionRow(Base):
    __tablename__ = "interactions"
    __table_args__ = (Index("history", "contact_id", "day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False
    )
    day: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    contact: Mapped[ContactRow] = relationship(back_populates="interactions")


class ReminderRow(Base):
    __tablename__ = "reminders"
    __table_args__ = (
        CheckConstraint("done IN (0, 1)", name="reminder_done_boolean"),
        Index("agenda", "done", "due"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contact_id: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False
    )
    due: Mapped[str] = mapped_column(Text, nullable=False)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    done: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    contact: Mapped[ContactRow] = relationship(back_populates="reminders")


class LinkRow(Base):
    __tablename__ = "links"
    __table_args__ = (
        CheckConstraint("a < b", name="link_order"),
        Index("links_right", "b"),
    )

    a: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), primary_key=True
    )
    b: Mapped[int] = mapped_column(
        ForeignKey("contacts.id", ondelete="CASCADE"), primary_key=True
    )
    label: Mapped[str] = mapped_column(Text, nullable=False)
    left_contact: Mapped[ContactRow] = relationship(
        foreign_keys=[a], back_populates="links_as_a"
    )
    right_contact: Mapped[ContactRow] = relationship(
        foreign_keys=[b], back_populates="links_as_b"
    )


class ProfileRow(Base):
    __tablename__ = "profile"
    __table_args__ = (CheckConstraint("id = 1", name="single_profile"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
