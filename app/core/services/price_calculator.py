"""価格計算サービス"""

import math
from typing import Any

from app.core.models.menu import MenuItem


class PriceCalculator:
    """商品価格の計算を担当するサービス"""

    @staticmethod
    def calculate_item_price_with_tax(item: MenuItem) -> int:
        """商品の税込み価格を計算

        Args:
            item: 商品

        Returns:
            税込み価格（端数切り上げ）
        """
        tax_amount = math.ceil(item.takeout_price * item.takeout_tax_rate / 100)
        return item.takeout_price + tax_amount

    @staticmethod
    def calculate_total_price(base_price: int, quantity: int, options: list[dict[str, Any]]) -> int:
        """商品の合計価格を計算

        Args:
            base_price: 商品の単価（税込み）
            quantity: 商品の数量
            options: オプションのリスト
                [{"option_price": 価格, "quantity": 数量}, ...]

        Returns:
            合計価格
        """
        total = base_price * quantity

        for option in options:
            option_price = option.get("option_price", 0)
            option_quantity = option.get("quantity", 1)
            total += option_price * option_quantity

        return total

    @staticmethod
    def calculate_order_total(items: list[Any]) -> int:
        """注文全体の合計金額を計算

        Args:
            items: ValidatedOrderItemのリスト

        Returns:
            合計金額
        """
        return sum(item.total_price for item in items)
