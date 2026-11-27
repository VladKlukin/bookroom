import os 
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker,DeclarativeBase
load_dotenv()

database_url = os.getenv("DATABASE_URL")

if not database_url:
    raise RuntimeError("Укажи DATABASE_URL в .env или в окружении")

engine = create_engine(database_url)
SessionLocal = sessionmaker(autoflush=True,bind=engine)
class Base(DeclarativeBase): pass