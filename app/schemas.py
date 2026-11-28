from pydantic import BaseModel,ConfigDict,Field
from datetime import datetime




class RoomOut(BaseModel):
     model_config = ConfigDict(from_attributes=True)

     id:int
     name:str
     capacity:int = Field(gt=0)

class UserCreate(BaseModel):


     username:str = Field(min_length=1,max_length=20)
     password:str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id:int
    username:str


class UserLogin(BaseModel):
    username:str = Field(min_length=1,max_length=20)
    password:str


class TokenOut(BaseModel):
    access_token:str
    token_type:str

class CreateBooking(BaseModel):
    room_id:int
    starts_at:datetime
    ends_at:datetime


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id:int
    room_id:int
    user_id:int
    starts_at:datetime
    ends_at:datetime

class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=20)
    capacity: int = Field(gt=0)