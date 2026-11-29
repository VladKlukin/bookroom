import uvicorn
from collections.abc import Generator
from fastapi import FastAPI, Depends, HTTPException
from .schemas import RoomOut,UserOut,UserCreate,TokenOut,UserLogin,BookingOut,CreateBooking,RoomCreate
from sqlalchemy.orm import Session
from sqlalchemy import select
from .database import SessionLocal,create_access_token,get_current_user_id
from .models import Rooms,Users,Bookings
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from psycopg.errors import UniqueViolation,ExclusionViolation
from sqlalchemy.exc import IntegrityError
from datetime import time
from zoneinfo import ZoneInfo
from pathlib import Path
from fastapi.staticfiles import StaticFiles

OFFICE_TZ = ZoneInfo("Asia/Yekaterinburg")
app = FastAPI()

app.mount(
    "/site",
    StaticFiles(directory=Path(__file__).parent / "static", html=True),
    name="site",
)
password_hasher = PasswordHasher()
def get_session() -> Generator[Session,None,None]:
    """
    Открывает сессию базы данных для обработки запроса.
    Yields:
        Сессия SQLAlchemy. При выходе из блока with сессия закрывается.
    """
    with SessionLocal() as session:
        yield session



@app.get("/rooms",response_model=list[RoomOut])
def get_rooms(db: Session = Depends(get_session)) -> list[Rooms]:
    """
    Возвращает список переговорных.
    Args:
        db: Сессия SQLAlchemy, которую передаёт FastAPI.
    Returns:
        Список объектов Rooms. В HTTP-ответе FastAPI преобразует их
        в список по схеме RoomOut. Если комнат нет, возвращает пустой список.
    """
    return  db.scalars(select(Rooms)).all()


@app.post("/auth/register",response_model=UserOut,status_code=201)
def create_user(data :UserCreate, db : Session = Depends(get_session)) -> Users:
    """Регистрирует пользователя.

    Args:
        data: Имя пользователя и пароль из тела запроса.
        db: Сессия базы данных, которую передаёт FastAPI.

    Returns:
        Сохранённый объект Users. В HTTP-ответе клиент получит id и username.
    """
    user = Users(
    username=data.username,
    password_hash=password_hasher.hash(data.password),
    is_admin=False
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user

@app.post("/auth/login",response_model=TokenOut)
def log(data :UserLogin, db : Session = Depends(get_session)) -> TokenOut:
    """Проверяет учётные данные и выдаёт токен доступа.

    Args:
        data: Имя пользователя и пароль из тела запроса.
        db: Сессия SQLAlchemy для поиска пользователя.

    Returns:
        TokenOut с JWT в поле access_token и типом токена bearer.

    Raises:
        HTTPException: 401, если пользователь не найден или пароль неверный.
    """
    user = db.scalar(select(Users).where(Users.username == data.username))

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Неверное имя пользователя или пароль",
        )
    try:
        password_hasher.verify(user.password_hash, data.password)
    except VerifyMismatchError:
        raise HTTPException(
            status_code=401,
            detail="Неверное имя пользователя или пароль",
    )
    return TokenOut(
            access_token=create_access_token(user.id),
            token_type="bearer")

@app.post("/bookings",response_model=BookingOut,status_code=201)
def booking(data:CreateBooking,db : Session = Depends(get_session),user_id: int = Depends(get_current_user_id)) -> Bookings:
    """Бронирует переговорную для текущего пользователя.

    Args:
        data: ID комнаты, время начала и время окончания брони.
        db: Сессия SQLAlchemy для проверки доступности и сохранения брони.
        user_id: ID пользователя из проверенного токена.

    Returns:
    Сохранённый объект Bookings. FastAPI возвращает его по схеме
    BookingOut со статусом 201 Created.

    Raises:
        HTTPException: 404, если комната не найдена.
        HTTPException: 422, если окончание брони совпадает с началом
        или наступает раньше.
        HTTPException: 409, если выбранное время пересекается
        с существующей бронью этой комнаты.
    """
    room = db.get(Rooms,data.room_id)
    if data.starts_at.utcoffset() is None or data.ends_at.utcoffset() is None:
        raise HTTPException(
            status_code=422,
            detail="Укажи часовой пояс для начала и окончания брони",
        )

    if data.starts_at >= data.ends_at:
        raise HTTPException(
            status_code=422,
            detail="Время окончания должно быть позже начала",
        )

    starts_at = data.starts_at.astimezone(OFFICE_TZ)
    ends_at = data.ends_at.astimezone(OFFICE_TZ)

    if (
        starts_at.date() != ends_at.date()
        or starts_at.weekday() >= 5
        or starts_at.time() < time(9, 0)
        or ends_at.time() > time(18, 0)
    ):
        raise HTTPException(
            status_code=422,
            detail="Переговорные доступны по будням с 09:00 до 18:00 по Екатеринбургу",
        )
    if room is None:
        raise HTTPException(status_code=404, detail="Комната не найдена")
    
    if data.starts_at >= data.ends_at:
        raise HTTPException(
            status_code=422,
            detail="Такой интервал недопустим: время окончания должно быть строго позже начала."
        ) 
    conflict_id = db.scalar(
    select(Bookings.id)
    .where(
        Bookings.room_id == data.room_id,
        Bookings.starts_at < data.ends_at,
        Bookings.ends_at > data.starts_at,
    )
    .limit(1)
)
    if conflict_id is not None:
        raise HTTPException(
        status_code=409,
        detail="Комната уже забронирована на это время",
    )
    new_booking = Bookings(
        room_id = data.room_id,
        user_id = user_id,
        starts_at = data.starts_at,
        ends_at = data.ends_at
    )
    db.add(new_booking)
    try:
        db.commit()
    except  IntegrityError as exc:
        db.rollback()
        if (
            isinstance(exc.orig, ExclusionViolation)
            and exc.orig.diag.constraint_name == "booking_no_overlap"):
            raise HTTPException(
            status_code=409,
            detail="Комната уже забронирована на это время",
        ) from exc
        raise
    db.refresh(new_booking)

    return new_booking

@app.get("/bookings/me",response_model=list[BookingOut])
def get_my_bookings(db : Session = Depends(get_session),user_id : int = Depends(get_current_user_id)) -> list[BookingOut]:
    """
    Возвращает брони текущего пользователя.

    Args:
        db: Сессия SQLAlchemy для чтения броней.
        user_id: ID пользователя из проверенного токена.

    Returns:
        Список объектов Bookings. FastAPI формирует ответ по схеме
        list[BookingOut]. Если у пользователя нет броней, список пустой.
    """
    return db.scalars(select(Bookings).where(Bookings.user_id == user_id)).all()

@app.delete("/booking/{booking_id}",status_code=204)
def canсel_booking(booking_id:int,db:Session = Depends(get_session),user_id:int = Depends(get_current_user_id)) -> None:
    """
    Отменяет бронь текущего пользователя.

    Args:
        booking_id: ID брони из пути запроса.
        db: Сессия SQLAlchemy для поиска и удаления брони.
        user_id: ID пользователя из проверенного токена.

    Returns:
        None. При успешном удалении API отвечает со статусом 204 без тела.

    Raises:
        HTTPException: 404, если у текущего пользователя нет брони с таким ID.
    """
    booking = db.scalar(select(Bookings).where(Bookings.id == booking_id,Bookings.user_id == user_id))
    if booking is None:
        raise HTTPException(
            status_code=404,
            detail="Бронь не существует"
        )
    db.delete(booking)
    db.commit()

def require_admin(db:Session = Depends(get_session) ,user_id : int = Depends(get_current_user_id)) -> None:
    """
    Проверяет права администратора у текущего пользователя.

    Args:
        db: Сессия SQLAlchemy для проверки поля is_admin.
        user_id: ID пользователя из проверенного токена.

    Raises:
        HTTPException: 403, если пользователь отсутствует или у него нет
        прав администратора.
    """
    is_admin = db.scalar(select(Users.is_admin).where(Users.id == user_id))

    if not is_admin:
        raise HTTPException(
            status_code=403,
            detail="Требуются права администратора"
        )


@app.post("/rooms", response_model=RoomOut, status_code=201,dependencies=[Depends(require_admin)])
def create_room(data: RoomCreate, db: Session = Depends(get_session)) -> Rooms:
    """
    Создаёт переговорную. Доступно только администраторам.

    Args:
        data: Название и вместимость новой переговорной.
        db: Сессия SQLAlchemy для сохранения комнаты.

    Returns:
        Сохранённый объект Rooms. FastAPI возвращает его по схеме
        RoomOut со статусом 201 Created.

    Raises:
        HTTPException: 409, если комната с таким названием уже существует.
    """
    room = Rooms(name=data.name, capacity=data.capacity)
    db.add(room)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if isinstance(exc.orig, UniqueViolation):
            raise HTTPException(
                status_code=409,
                detail="Комната с таким названием уже существует",
            ) from exc
        raise

    db.refresh(room)
    return room
if __name__== "__main__":
    uvicorn.run("app.main:app",reload=True)