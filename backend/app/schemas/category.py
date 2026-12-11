from pydantic import BaseModel, ConfigDict


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str | None  # None với danh mục user tự tạo
    name: str
    is_fixed: bool
