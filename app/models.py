from .database import Base
from sqlalchemy import Integer,String,Text,ForeignKey,DateTime,CheckConstraint,Boolean,false,literal_column,func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from datetime import datetime

class Users(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer,primary_key=True,autoincrement=True)
    username: Mapped[str] = mapped_column(String(20),unique=True,nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean,nullable=False,server_default=false())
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

    

    id: Mapped[int] = mapped_column(Integer,autoincrement=True,primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"),nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"),nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),nullable=False)
    
    __table_args__ = (
            CheckConstraint("ends_at > starts_at"),
            ExcludeConstraint(
            ("room_id", "="),
            (func.tstzrange(starts_at, ends_at, literal_column("'[)'")), "&&"),
            name="booking_no_overlap",
            using="gist",
        ),
        )