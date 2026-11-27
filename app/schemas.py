from pydantic import BaseModel,ConfigDict,Field




class RoomOut(BaseModel):
     model_config = ConfigDict(from_attributes=True)

     id:int
     name:str
     capacity:int = Field(gt=0)