import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: str | None
    email: str | None
    auth_provider: str
    monthly_income: int
    fixed_expenses: int
    savings_goal: int
    timezone: str
    created_at: datetime
