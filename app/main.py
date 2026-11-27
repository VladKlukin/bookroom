import uvicorn
from collections.abc import Generator
from fastapi import FastAPI, Depends, HTTPException
from .schemas import RoomOut,UserOut,UserCreate,TokenOut,UserLogin
from sqlalchemy.orm import Session
from sqlalchemy import select
from .database import SessionLocal,create_access_token
from .models import Rooms,Users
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




if __name__== "__main__":
    uvicorn.run("app.main:app",reload=True)