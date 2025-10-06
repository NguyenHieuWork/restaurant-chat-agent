"""注文関連のデータモデル"""

from typing import Any

from pydantic import BaseModel, Field


class ParsedOrderItem(BaseModel):
    """パースされた注文アイテム"""

    item_name: str = Field(..., description="商品名")
    quantity: int = Field(default=1, ge=1, description="数量")
    options: list[dict[str, Any]] = Field(default_factory=list, description="オプションリスト")


class ValidatedOrderItem(BaseModel):
    """検証済みの注文アイテム"""

    item_id: str = Field(..., description="商品ID")
    item_name: str = Field(..., description="商品名")
    quantity: int = Field(..., ge=1, description="数量")
    unit_price: int = Field(..., ge=0, description="単価（税込）")
    total_price: int = Field(..., ge=0, description="合計金額（税込）")
    options: list[dict[str, Any]] = Field(default_factory=list, description="オプションリスト")


class OrderValidationResult(BaseModel):
    """注文検証結果"""

    success: bool = Field(..., description="検証成功フラグ")
    items: list[ValidatedOrderItem] = Field(default_factory=list, description="検証済みアイテムリスト")
    total_amount: int = Field(default=0, ge=0, description="合計金額")
    message: str = Field(..., description="メッセージ")
    errors: list[str] = Field(default_factory=list, description="エラーリスト")
