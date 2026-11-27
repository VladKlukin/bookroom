import os 
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker,DeclarativeBase
from datetime import datetime, timedelta,timezone
import jwt

load_dotenv()

jwt_secret = os.environ["JWT_SECRET"]
database_url = os.getenv("DATABASE_URL")

def create_access_token(user_id: int) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    payload = {
        "sub": str(user_id),
        "exp": expires_at,
    }
    return jwt.encode(payload, jwt_secret, algorithm="HS256")

if not database_url:
    raise RuntimeError("Укажи DATABASE_URL в .env или в окружении")

engine = create_engine(database_url)
SessionLocal = sessionmaker(autoflush=True,bind=engine)
class Base(DeclarativeBase): pass