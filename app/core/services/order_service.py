"""注文サービス"""

import logging
from typing import Any

from app.core.interfaces.repositories.menu_item_cache_repository_interface import IMenuItemCacheRepository
from app.core.models.order import OrderValidationResult, ValidatedOrderItem
from app.core.services.order_validator import OrderValidator
from app.core.services.price_calculator import PriceCalculator

logger = logging.getLogger(__name__)


class OrderService:
    """注文に関する処理を提供するサービス"""

    def __init__(self, menu_repository: IMenuItemCacheRepository):
        self.menu_repository = menu_repository
        self.validator = OrderValidator()
        self.price_calculator = PriceCalculator()

    def parse_user_order_items(self, order_items: list[dict[str, Any]]) -> OrderValidationResult:
        """ユーザーから発話された注文商品をパースして処理

        Args:
            order_items: 構造化された注文アイテムのリスト
                [{
                    "item_name": "商品名",
                    "quantity": 数量,
                    "options": [{"option_name": "オプション名", "quantity": 数量}]
                }]

        Returns:
            処理結果
        """
        if not order_items:
            return OrderValidationResult(
                success=False,
                message="申し訳ございません。商品を聞き取ることができませんでした。もう一度お願いできますでしょうか。",
                errors=["注文商品が指定されていません"],
                items=[],
                total_amount=0,
            )

        validated_items = []
        total_amount = 0
        errors = []

        for order_item in order_items:
            result = self._parse_single_item(order_item)

            if result["success"]:
                validated_item = ValidatedOrderItem(**result["validated_item"])
                validated_items.append(validated_item)
                total_amount += validated_item.total_price
            else:
                errors.append(result["error"])

        if errors:
            return OrderValidationResult(
                success=False,
                message="、".join(errors),
                errors=errors,
                items=[],
                total_amount=0,
            )

        return OrderValidationResult(
            success=True,
            items=validated_items,
            total_amount=total_amount,
            message=f"ご注文を確認しました。合計金額は{total_amount}円です。",
        )

    def _parse_single_item(self, order_item: dict[str, Any]) -> dict[str, Any]:
        """ユーザーから発話された単一商品をパース"""
        item_name = order_item.get("item_name", "")
        quantity = order_item.get("quantity", 1)
        options = order_item.get("options", [])

        # 商品を検索
        menu_item = self.menu_repository.find_by_name(item_name)
        if not menu_item:
            return {"success": False, "error": f"申し訳ございません。{item_name}という商品は取り扱いしておりません。"}

        # 商品の利用可能性を検証
        is_valid, error_msg = self.validator.validate_item_availability(menu_item)
        if not is_valid:
            return {"success": False, "error": error_msg}

        # 数量を検証
        is_valid, error_msg = self.validator.validate_item_quantity(menu_item, quantity)
        if not is_valid:
            return {"success": False, "error": error_msg}

        # 価格を計算
        item_price = self.price_calculator.calculate_item_price_with_tax(menu_item)

        # オプションの処理
        validated_options = []
        option_errors = []

        for option in options:
            option_result = self._parse_option(menu_item, option)

            if option_result["success"]:
                validated_options.append(option_result["validated_option"])
            else:
                option_errors.append(option_result["error"])

        if option_errors:
            return {"success": False, "error": f"{item_name}のオプション: " + "、".join(option_errors)}

        # オプショングループごとの合計数量チェック
        group_errors = self._validate_option_group_quantities(menu_item, validated_options)
        if group_errors:
            return {"success": False, "error": "、".join(group_errors)}

        # 合計価格を計算
        total_price = self.price_calculator.calculate_total_price(item_price, quantity, validated_options)

        return {
            "success": True,
            "validated_item": {
                "item_id": menu_item.id,
                "item_name": menu_item.name,
                "quantity": quantity,
                "unit_price": item_price,
                "total_price": total_price,
                "options": validated_options,
            },
        }

    def _parse_option(self, menu_item: Any, option: dict[str, Any]) -> dict[str, Any]:
        """ユーザーから発話されたオプションをパース"""
        option_name = option.get("option_name", "")
        option_quantity = option.get("quantity", 1)

        # オプションを検索
        result = self.menu_repository.find_option_in_item(menu_item, option_name)
        if not result:
            return {"success": False, "error": f"{option_name}は選択できません"}

        option_item, option_group = result

        # オプション数量を検証
        is_valid, error_msg = self.validator.validate_option_quantity(option_group, option_quantity)
        if not is_valid:
            return {"success": False, "error": f"{option_name}は{error_msg}"}

        # オプション価格を計算
        option_price = self.price_calculator.calculate_item_price_with_tax(option_item)

        return {
            "success": True,
            "validated_option": {
                "option_id": option_item.id,
                "option_name": option_item.name,
                "option_price": option_price,
                "quantity": option_quantity,
            },
        }

    def _validate_option_group_quantities(self, menu_item: Any, validated_options: list[dict[str, Any]]) -> list[str]:
        """オプショングループごとの合計数量を検証"""
        errors = []

        # オプショングループごとに数量を集計
        for group in menu_item.option_groups:
            group_total = 0

            # このグループに属するオプションの数量を合計
            for option in validated_options:
                option_id = option["option_id"]
                # このオプションがグループに属するか確認
                for group_item in group.items:
                    if group_item.id == option_id:
                        group_total += option["quantity"]
                        break

            # グループの合計数量を検証
            is_valid, error_msg = self.validator.validate_option_group_total(group, group_total)
            if not is_valid:
                errors.append(error_msg)

        return errors
