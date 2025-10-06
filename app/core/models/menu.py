"""メニュー関連のデータモデル"""

from typing import Any

from pydantic import BaseModel, Field


class OptionGroup(BaseModel):
    """オプショングループを表すデータクラス"""

    id: str = Field(..., description="オプショングループID")
    title: str = Field(..., description="オプショングループ名")
    delivery_store_item_sort_objects: list[dict[str, Any]] = Field(
        default_factory=list, description="関連商品のソートオブジェクト"
    )
    quantity: dict[str, int] = Field(
        default_factory=lambda: {"min": 0, "max": 1, "max_same_option": 1},
        description="数量制限（min: 最小個数, max: 最大個数, max_same_option: 同一オプション最大個数）",
    )
    # 循環参照を避けるため、前方参照を使用
    items: list["MenuItem"] = Field(default_factory=list, description="グループに属する商品")


class MenuItem(BaseModel):
    """メニューアイテムを表すデータクラス"""

    id: str = Field(..., description="メニューID")
    delivery_store_id: str = Field(..., description="配送店舗ID")
    delivery_store_option_group_sort_objects: list[dict[str, Any]] = Field(
        default_factory=list, description="オプショングループソートオブジェクト"
    )
    sales_end_at: str | None = Field(default=None, description="販売終了日時")
    sales_start_at: str | None = Field(default=None, description="販売開始日時")
    sales_state: str = Field(default="AVAILABLE", description="販売状態")
    takeout_price: int = Field(..., ge=0, description="テイクアウト価格")
    takeout_tax_rate: int = Field(..., description="テイクアウト税率")
    takeout_pos_code: str | None = Field(default=None, description="テイクアウトPOSコード")
    takeout_pos_code_case_option_group_item: str | None = Field(
        default=None, description="オプショングループアイテム用POSコード"
    )
    takeout_available: bool = Field(default=True, description="テイクアウト可能フラグ")
    name: str = Field(..., description="商品名")
    kana_name: str = Field(default="", description="商品名（かな）")
    description: str = Field(default="", description="商品説明")
    can_serve_alone: bool = Field(default=True, description="単品提供可能フラグ")
    available: bool = Field(default=True, description="利用可能フラグ")
    order_method: str = Field(default="TAKE_OUT", description="注文方法")
    sales_period_type: str = Field(default="NONE", description="販売期間タイプ")
    relative_sales_start_at: int | None = Field(default=None, description="相対販売開始日（日数）")
    relative_sales_end_at: int | None = Field(default=None, description="相対販売終了日（日数）")
    limit_of_purchase: int | None = Field(default=None, description="購入数制限")
    unit_price: int = Field(default=0, description="単価")
    option_groups: list[OptionGroup] = Field(default_factory=list, description="関連するオプショングループ")


class OrderItem(BaseModel):
    """注文アイテムを表すデータクラス"""

    item_id: str = Field(..., description="アイテムID")
    item_name: str = Field(..., description="アイテム名")
    item_kana_name: str = Field(..., description="アイテム名（かな）")
    quantity: int = Field(..., ge=1, description="数量")
    unit_price: int = Field(..., ge=0, description="単価")
    options: list[tuple[str, str, int, int]] = Field(
        default_factory=list, description="オプションリスト (option_id, option_name, unit_price, quantity)"
    )

    @property
    def total_price(self) -> int:
        """アイテムの合計金額を計算"""
        base_price = self.unit_price * self.quantity
        option_price = sum(price * qty for _, _, price, qty in self.options)
        return base_price + option_price


# 前方参照の解決
OptionGroup.model_rebuild()
