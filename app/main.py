import uvicorn
from collections.abc import Generator
from fastapi import FastAPI, Depends, HTTPException
from .schemas import RoomOut,UserOut,UserCreate,TokenOut,UserLogin,BookingOut,CreateBooking
from sqlalchemy.orm import Session
from sqlalchemy import select
from .database import SessionLocal,create_access_token,get_current_user_id
from .models import Rooms,Users,Bookings
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
app = FastAPI()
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
def get_rooms(db: Session = Depends(get_session)):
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
def create_user(data :UserCreate, db : Session = Depends(get_session)):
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
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user

@app.post("/auth/login",response_model=TokenOut)
def log(data :UserLogin, db : Session = Depends(get_session)):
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
def booking(data:CreateBooking,db : Session = Depends(get_session),user_id: int = Depends(get_current_user_id)):
    room = db.get(Rooms,data.room_id)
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
    db.commit()
    db.refresh(new_booking)

    return new_booking





if __name__== "__main__":
    uvicorn.run("app.main:app",reload=True)