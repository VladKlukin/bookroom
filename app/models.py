from .database import Base
from sqlalchemy import Integer,String,Text,ForeignKey,DateTime,CheckConstraint,Boolean
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime

class Users(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer,primary_key=True,autoincrement=True)
    username: Mapped[str] = mapped_column(String(20),unique=True,nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean,nullable=False)
    password_hash: Mapped[str] = mapped_column(Text,nullable=False)

class Rooms(Base):
    __tablename__ = "rooms"

    __table_args__ = (
        CheckConstraint(
            "capacity > 0"
        ),
    )
    id: Mapped[int] = mapped_column(Integer,primary_key=True,autoincrement=True)
    name: Mapped[str] = mapped_column(String(20),unique=True,nullable=False)
    capacity: Mapped[int] = mapped_column(Integer,nullable=False)


class Bookings(Base):
    __tablename__ = "bookings"

    __table_args__ = (
        CheckConstraint("ends_at > starts_at"),
    )

    id: Mapped[int] = mapped_column(Integer,autoincrement=True,primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"),nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"),nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),nullable=False)