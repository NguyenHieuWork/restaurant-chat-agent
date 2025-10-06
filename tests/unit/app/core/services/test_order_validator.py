"""OrderValidatorのテスト"""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from app.core.models.menu import MenuItem
from app.core.services.order_validator import OrderValidator


class TestOrderValidator:
    """OrderValidatorのテストクラス"""

    @pytest.fixture
    def validator(self):
        """テスト用のOrderValidatorインスタンス"""
        return OrderValidator()

    @pytest.fixture
    def valid_menu_item(self):
        """有効なメニューアイテム"""
        return MenuItem(
            id="item1",
            delivery_store_id="store1",
            name="ハンバーガー",
            can_serve_alone=True,
            sales_state="AVAILABLE",
            order_method="TAKE_OUT",
            sales_period_type="NONE",
            takeout_price=500,
            takeout_tax_rate=8,
            limit_of_purchase=None,
        )

    def test_validate_item_availability_success(self, validator, valid_menu_item):
        """商品の注文可能性検証 - 成功"""
        result, error = validator.validate_item_availability(valid_menu_item)
        assert result is True
        assert error is None

    def test_validate_item_availability_not_serve_alone(self, validator, valid_menu_item):
        """商品の注文可能性検証 - 単品提供不可"""
        valid_menu_item.can_serve_alone = False
        result, error = validator.validate_item_availability(valid_menu_item)
        assert result is False
        assert "単品でのご注文はできません" in error

    def test_validate_item_availability_sold_out(self, validator, valid_menu_item):
        """商品の注文可能性検証 - 品切れ"""
        valid_menu_item.sales_state = "SOLD_OUT"
        result, error = validator.validate_item_availability(valid_menu_item)
        assert result is False
        assert "現在品切れです" in error

    def test_validate_item_availability_not_takeout(self, validator, valid_menu_item):
        """商品の注文可能性検証 - テイクアウト不可"""
        valid_menu_item.order_method = "DINE_IN"
        result, error = validator.validate_item_availability(valid_menu_item)
        assert result is False
        assert "テイクアウトできない商品です" in error

    def test_validate_item_availability_both_order_method(self, validator, valid_menu_item):
        """商品の注文可能性検証 - BOTH（テイクアウト・店内両方可）"""
        valid_menu_item.order_method = "BOTH"
        result, error = validator.validate_item_availability(valid_menu_item)
        assert result is True
        assert error is None

    @patch("app.core.services.order_validator.datetime")
    def test_validate_item_availability_absolute_period_valid(self, mock_datetime, validator, valid_menu_item):
        """商品の注文可能性検証 - 絶対期間内"""
        now = datetime(2024, 1, 15, 12, 0)
        mock_datetime.now.return_value = now
        mock_datetime.strptime.side_effect = datetime.strptime

        valid_menu_item.sales_period_type = "ABSOLUTE"
        valid_menu_item.sales_start_at = "202401010000"
        valid_menu_item.sales_end_at = "202401310000"

        result, error = validator.validate_item_availability(valid_menu_item)
        assert result is True
        assert error is None

    @patch("app.core.services.order_validator.datetime")
    def test_validate_item_availability_absolute_period_before_start(self, mock_datetime, validator, valid_menu_item):
        """商品の注文可能性検証 - 絶対期間前"""
        now = datetime(2023, 12, 15, 12, 0)
        mock_datetime.now.return_value = now
        mock_datetime.strptime.side_effect = datetime.strptime

        valid_menu_item.sales_period_type = "ABSOLUTE"
        valid_menu_item.sales_start_at = "202401010000"
        valid_menu_item.sales_end_at = "202401310000"

        result, error = validator.validate_item_availability(valid_menu_item)
        assert result is False
        assert "現在注文いただけません" in error

    @patch("app.core.services.order_validator.datetime")
    def test_validate_item_availability_absolute_period_after_end(self, mock_datetime, validator, valid_menu_item):
        """商品の注文可能性検証 - 絶対期間後"""
        now = datetime(2024, 2, 15, 12, 0)
        mock_datetime.now.return_value = now
        mock_datetime.strptime.side_effect = datetime.strptime

        valid_menu_item.sales_period_type = "ABSOLUTE"
        valid_menu_item.sales_start_at = "202401010000"
        valid_menu_item.sales_end_at = "202401310000"

        result, error = validator.validate_item_availability(valid_menu_item)
        assert result is False
        assert "現在注文いただけません" in error

    def test_validate_item_quantity_success(self, validator, valid_menu_item):
        """商品数量検証 - 成功"""
        result, error = validator.validate_item_quantity(valid_menu_item, 3)
        assert result is True
        assert error is None

    def test_validate_item_quantity_zero(self, validator, valid_menu_item):
        """商品数量検証 - ゼロ"""
        result, error = validator.validate_item_quantity(valid_menu_item, 0)
        assert result is False
        assert "数量は1個以上を指定してください" in error

    def test_validate_item_quantity_negative(self, validator, valid_menu_item):
        """商品数量検証 - 負の数"""
        result, error = validator.validate_item_quantity(valid_menu_item, -1)
        assert result is False
        assert "数量は1個以上を指定してください" in error

    def test_validate_item_quantity_over_limit(self, validator, valid_menu_item):
        """商品数量検証 - 購入制限超過"""
        valid_menu_item.limit_of_purchase = 3
        result, error = validator.validate_item_quantity(valid_menu_item, 5)
        assert result is False
        assert "1人3個までの購入制限" in error
        assert "3個以下でご注文ください" in error

    def test_validate_item_quantity_at_limit(self, validator, valid_menu_item):
        """商品数量検証 - 購入制限ちょうど"""
        valid_menu_item.limit_of_purchase = 3
        result, error = validator.validate_item_quantity(valid_menu_item, 3)
        assert result is True
        assert error is None

    def test_validate_option_quantity_success(self, validator):
        """オプション数量検証 - 成功"""
        option_group = MagicMock()
        option_group.quantity = {"max_same_option": 3}

        result, error = validator.validate_option_quantity(option_group, 2)
        assert result is True
        assert error is None

    def test_validate_option_quantity_over_limit(self, validator):
        """オプション数量検証 - 制限超過"""
        option_group = MagicMock()
        option_group.quantity = {"max_same_option": 2}

        result, error = validator.validate_option_quantity(option_group, 3)
        assert result is False
        assert "最大2個までです" in error

    def test_validate_option_group_total_success(self, validator):
        """オプショングループ合計検証 - 成功"""
        option_group = MagicMock()
        option_group.quantity = {"min": 1, "max": 3}
        option_group.title = "トッピング"

        result, error = validator.validate_option_group_total(option_group, 2)
        assert result is True
        assert error is None

    def test_validate_option_group_total_over_max(self, validator):
        """オプショングループ合計検証 - 最大超過"""
        option_group = MagicMock()
        option_group.quantity = {"min": 0, "max": 3}
        option_group.title = "トッピング"

        result, error = validator.validate_option_group_total(option_group, 5)
        assert result is False
        assert "最大3個までしか選択できません" in error

    def test_validate_option_group_total_under_min(self, validator):
        """オプショングループ合計検証 - 最小未満"""
        option_group = MagicMock()
        option_group.quantity = {"min": 2, "max": 5}
        option_group.title = "トッピング"

        result, error = validator.validate_option_group_total(option_group, 1)
        assert result is False
        assert "最低2個選択してください" in error

    def test_validate_option_group_total_no_min_requirement(self, validator):
        """オプショングループ合計検証 - 最小要件なし"""
        option_group = MagicMock()
        option_group.quantity = {"min": 0, "max": 3}
        option_group.title = "トッピング"

        result, error = validator.validate_option_group_total(option_group, 0)
        assert result is True
        assert error is None

    def test_relative_period_within_range(self, validator):
        """相対販売期間内（今日から3日後まで）"""
        menu_item = MenuItem(
            id="item_relative",
            delivery_store_id="store1",
            name="期間限定バーガー",
            can_serve_alone=True,
            sales_state="AVAILABLE",
            order_method="TAKE_OUT",
            sales_period_type="RELATIVE",
            takeout_price=1000,
            takeout_tax_rate=8,
            limit_of_purchase=None,
            relative_sales_start_at=0,  # 今日から
            relative_sales_end_at=3,  # 3日後まで
        )

        # 今日の12:00
        test_now = datetime(2024, 1, 15, 12, 0)

        with patch("app.core.services.order_validator.datetime") as mock_datetime:
            mock_datetime.now.return_value = test_now

            result = validator._is_within_sales_period(menu_item)
            assert result is True

    def test_relative_period_before_start(self, validator):
        """相対販売期間前（明日から開始）"""
        menu_item = MenuItem(
            id="item_future",
            delivery_store_id="store1",
            name="予約限定バーガー",
            can_serve_alone=True,
            sales_state="AVAILABLE",
            order_method="TAKE_OUT",
            sales_period_type="RELATIVE",
            takeout_price=1300,
            takeout_tax_rate=8,
            limit_of_purchase=None,
            relative_sales_start_at=1,  # 明日から
            relative_sales_end_at=5,  # 5日後まで
        )

        # 今日の12:00
        test_now = datetime(2024, 1, 15, 12, 0)

        with patch("app.core.services.order_validator.datetime") as mock_datetime:
            mock_datetime.now.return_value = test_now

            result = validator._is_within_sales_period(menu_item)
            assert result is False

    def test_relative_period_negative_values(self, validator):
        """相対販売期間（負の値 - 過去の期間）"""
        menu_item = MenuItem(
            id="item_past",
            delivery_store_id="store1",
            name="終了済みバーガー",
            can_serve_alone=True,
            sales_state="AVAILABLE",
            order_method="TAKE_OUT",
            sales_period_type="RELATIVE",
            takeout_price=950,
            takeout_tax_rate=8,
            limit_of_purchase=None,
            relative_sales_start_at=-5,  # 5日前から
            relative_sales_end_at=-1,  # 昨日まで
        )

        # 今日の12:00
        test_now = datetime(2024, 1, 15, 12, 0)

        with patch("app.core.services.order_validator.datetime") as mock_datetime:
            mock_datetime.now.return_value = test_now

            result = validator._is_within_sales_period(menu_item)
            assert result is False

    @patch("app.core.services.order_validator.datetime")
    def test_relative_period_integration_with_validation(self, mock_datetime, validator):
        """相対販売期間を含む総合的なバリデーション"""
        menu_item = MenuItem(
            id="item_integration",
            delivery_store_id="store1",
            name="統合テストバーガー",
            can_serve_alone=True,
            sales_state="AVAILABLE",
            order_method="TAKE_OUT",
            sales_period_type="RELATIVE",
            takeout_price=1200,
            takeout_tax_rate=8,
            limit_of_purchase=None,
            relative_sales_start_at=0,
            relative_sales_end_at=3,
        )

        # 期間内
        test_now = datetime(2024, 1, 16, 12, 0)
        mock_datetime.now.return_value = test_now

        result, error = validator.validate_item_availability(menu_item)
        assert result is True
        assert error is None
