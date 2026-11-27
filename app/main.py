import uvicorn
from collections.abc import Generator
from fastapi import FastAPI, Depends
from .schemas import RoomOut
from sqlalchemy.orm import Session
from sqlalchemy import select
from .database import SessionLocal
from .models import Rooms
app = FastAPI()

def get_session() -> Generator[Session,None,None]:
    with SessionLocal() as session:
        yield session



@app.get("/rooms",response_model=list[RoomOut])
def get_rooms(db: Session = Depends(get_session)):
    return  db.scalars(select(Rooms)).all()









if __name__== "__main__":
    uvicorn.run("app.main:app",reload=True)