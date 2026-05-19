from pydantic import BaseModel


class UserRegister(BaseModel):
    username: str
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class ApiKeyUpdate(BaseModel):
    api_key: str


class ModelConfigUpdate(BaseModel):
    base_url: str | None = None
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None


class ChatRequest(BaseModel):
    message: str
    history: list = []
    session_id: int | None = None


class SessionTitleUpdate(BaseModel):
    title: str