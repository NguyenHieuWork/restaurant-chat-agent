"""注文内容の純粋なバリデーター"""

import logging
from datetime import datetime, timedelta
from typing import Any, cast

from app.core.models.menu import MenuItem

logger = logging.getLogger(__name__)


class OrderValidator:
    """注文内容の純粋なバリデーションを行うクラス"""

    def validate_item_availability(self, menu_item: MenuItem) -> tuple[bool, str | None]:
        """商品の注文可能性を検証

        Args:
            menu_item: 検証対象の商品

        Returns:
            (成功フラグ, エラーメッセージ)
        """
        # 単品提供可能かチェック
        if not menu_item.can_serve_alone:
            return False, f"申し訳ございません。{menu_item.name}は単品でのご注文はできません。"

        # 販売状態をチェック
        if menu_item.sales_state != "AVAILABLE":
            return False, f"申し訳ございません。{menu_item.name}は現在品切れです。別の商品名をお願いします。"

        # 販売期間をチェック
        if not self._is_within_sales_period(menu_item):
            return False, f"申し訳ございません。{menu_item.name}は現在注文いただけません。別の商品名をお願いします。"

        # テイクアウト可能かチェック
        if menu_item.order_method not in ["TAKE_OUT", "BOTH"]:
            return (
                False,
                f"申し訳ございません。{menu_item.name}はテイクアウトできない商品です。別の商品名をお願いします。",
            )

        return True, None

    def validate_item_quantity(self, menu_item: MenuItem, quantity: int) -> tuple[bool, str | None]:
        """商品の数量を検証

        Args:
            menu_item: 商品
            quantity: 注文数量

        Returns:
            (成功フラグ, エラーメッセージ)
        """
        if quantity <= 0:
            return False, "数量は1個以上を指定してください。"

        # 購入数制限をチェック
        if menu_item.limit_of_purchase is not None and quantity > int(menu_item.limit_of_purchase):
            return False, (
                f"申し訳ございません。{menu_item.name}は1人{menu_item.limit_of_purchase}個までの購入制限があります。"
                f"{menu_item.limit_of_purchase}個以下でご注文ください。"
            )

        return True, None

    def validate_option_quantity(self, option_group: Any, option_quantity: int) -> tuple[bool, str | None]:
        """オプションの数量を検証

        Args:
            option_group: オプショングループ
            option_quantity: オプションの数量

        Returns:
            (成功フラグ, エラーメッセージ)
        """
        max_same_option = option_group.quantity.get("max_same_option", 1)
        if option_quantity > max_same_option:
            return False, f"最大{max_same_option}個までです"

        return True, None

    def validate_option_group_total(self, option_group: Any, group_total: int) -> tuple[bool, str | None]:
        """オプショングループの合計数量を検証

        Args:
            option_group: オプショングループ
            group_total: グループ内の合計数量

        Returns:
            (成功フラグ, エラーメッセージ)
        """
        max_quantity = option_group.quantity.get("max", 1)
        if group_total > max_quantity:
            return False, (
                f"申し訳ございません。{option_group.title}は最大{max_quantity}個までしか選択できません。"
                f"トッピングの合計を{max_quantity}個以下に調整していただけますか？"
            )

        min_quantity = option_group.quantity.get("min", 0)
        if min_quantity > 0 and group_total < min_quantity:
            return False, f"{option_group.title}から最低{min_quantity}個選択してください。"

        return True, None

    def _is_within_sales_period(self, menu_item: MenuItem) -> bool:
        """商品が販売期間内かチェック"""
        if menu_item.sales_period_type == "NONE":
            return True

        now = datetime.now()

        if menu_item.sales_period_type == "ABSOLUTE":
            # 絶対期間の場合
            if menu_item.sales_start_at is not None:
                # YYYYMMDDHHmm形式の文字列をdatetimeに変換
                start_time = datetime.strptime(cast(str, menu_item.sales_start_at), "%Y%m%d%H%M")
                if now < start_time:
                    return False

            if menu_item.sales_end_at is not None:
                end_time = datetime.strptime(cast(str, menu_item.sales_end_at), "%Y%m%d%H%M")
                if now > end_time:
                    return False

        elif menu_item.sales_period_type == "RELATIVE":
            # 相対期間の場合
            # relative_sales_start_atとrelative_sales_end_atは日数を表す整数
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

            # 販売開始日のチェック
            if menu_item.relative_sales_start_at is not None:
                # 今日から指定日数後の開始時刻（0:00）
                start_date = today_start + timedelta(days=cast(int, menu_item.relative_sales_start_at))
                if now < start_date:
                    return False

            # 販売終了日のチェック
            if menu_item.relative_sales_end_at is not None:
                # 今日から指定日数後の終了時刻（23:59:59）
                end_date = today_start + timedelta(days=cast(int, menu_item.relative_sales_end_at))
                end_date = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)
                if now > end_date:
                    return False

        return True
