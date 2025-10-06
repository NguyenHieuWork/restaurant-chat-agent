"""PriceCalculatorのテスト"""

from unittest.mock import Mock

from app.core.models.menu import MenuItem
from app.core.services.price_calculator import PriceCalculator


class TestPriceCalculator:
    """PriceCalculatorのテストクラス"""

    def test_calculate_item_price_with_tax_切り上げ(self):
        """税込み価格計算（端数切り上げ）のテスト"""
        item = Mock(spec=MenuItem)
        item.takeout_price = 928
        item.takeout_tax_rate = 8

        price = PriceCalculator.calculate_item_price_with_tax(item)

        # 928 * 8% = 74.24 → 75（切り上げ）
        # 928 + 75 = 1003
        assert price == 1003

    def test_calculate_item_price_with_tax_端数なし(self):
        """税込み価格計算（端数なし）のテスト"""
        item = Mock(spec=MenuItem)
        item.takeout_price = 1000
        item.takeout_tax_rate = 10

        price = PriceCalculator.calculate_item_price_with_tax(item)

        # 1000 * 10% = 100（端数なし）
        # 1000 + 100 = 1100
        assert price == 1100

    def test_calculate_total_price_オプションなし(self):
        """合計価格計算（オプションなし）のテスト"""
        base_price = 1000
        quantity = 2
        options = []

        total = PriceCalculator.calculate_total_price(base_price, quantity, options)

        assert total == 2000

    def test_calculate_total_price_オプションあり(self):
        """合計価格計算（オプションあり）のテスト"""
        base_price = 1000
        quantity = 2
        options = [
            {"option_price": 100, "quantity": 1},
            {"option_price": 200, "quantity": 2},
        ]

        total = PriceCalculator.calculate_total_price(base_price, quantity, options)

        # 1000 * 2 + 100 * 1 + 200 * 2 = 2000 + 100 + 400 = 2500
        assert total == 2500

    def test_calculate_order_total(self):
        """注文全体の合計金額計算のテスト"""
        items = [
            Mock(total_price=1000),
            Mock(total_price=2000),
            Mock(total_price=1500),
        ]

        total = PriceCalculator.calculate_order_total(items)

        assert total == 4500
