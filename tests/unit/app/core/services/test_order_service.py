"""OrderServiceのテスト"""

from unittest.mock import Mock, create_autospec

from app.core.infrastructure.repositories.menu_item_cache_repository import MenuItemCacheRepository
from app.core.models.menu import MenuItem, OptionGroup
from app.core.services.order_service import OrderService


class TestOrderService:
    """OrderServiceのテストクラス"""

    def setup_method(self):
        """テストメソッドごとのセットアップ"""
        # モックリポジトリの作成
        self.mock_repository = create_autospec(MenuItemCacheRepository, spec_set=True)
        self.order_service = OrderService(self.mock_repository)

    def _create_mock_menu_item(
        self,
        id="item-1",
        name="テスト商品",
        price=1000,
        tax_rate=8,
        can_serve_alone=True,
        sales_state="AVAILABLE",
        order_method="TAKE_OUT",
        option_groups=None,
    ):
        """テスト用のMenuItemモックを作成"""
        item = Mock(spec=MenuItem)
        item.id = id
        item.name = name
        item.takeout_price = price
        item.takeout_tax_rate = tax_rate
        item.can_serve_alone = can_serve_alone
        item.sales_state = sales_state
        item.order_method = order_method
        item.sales_period_type = "NONE"
        item.limit_of_purchase = None
        item.option_groups = option_groups or []
        return item

    def _create_mock_option_group(self, id="group-1", title="オプション", items=None):
        """テスト用のOptionGroupモックを作成"""
        group = Mock(spec=OptionGroup)
        group.id = id
        group.title = title
        group.quantity = {"min": 0, "max": 3, "max_same_option": 2}
        group.items = items or []
        return group

    def test_parse_user_order_items_空の注文(self):
        """空の注文リストの処理"""
        result = self.order_service.parse_user_order_items([])

        assert not result.success
        assert "商品を聞き取ることができませんでした" in result.message
        assert len(result.items) == 0

    def test_parse_user_order_items_商品が見つからない(self):
        """存在しない商品の注文"""
        self.mock_repository.find_by_name.return_value = None

        result = self.order_service.parse_user_order_items([{"item_name": "存在しない商品", "quantity": 1}])

        assert not result.success
        assert "存在しない商品という商品は取り扱いしておりません" in result.message
        self.mock_repository.find_by_name.assert_called_once_with("存在しない商品")

    def test_parse_user_order_items_正常な注文(self):
        """正常な商品注文の処理"""
        mock_item = self._create_mock_menu_item(name="唐揚げ弁当", price=800, tax_rate=8)
        self.mock_repository.find_by_name.return_value = mock_item

        result = self.order_service.parse_user_order_items([{"item_name": "唐揚げ弁当", "quantity": 2}])

        assert result.success
        assert len(result.items) == 1
        assert result.items[0].item_name == "唐揚げ弁当"
        assert result.items[0].quantity == 2
        # 価格計算: 800 * 1.08 = 864（税込）、864 * 2 = 1728
        assert result.items[0].unit_price == 864
        assert result.items[0].total_price == 1728
        assert result.total_amount == 1728

    def test_parse_user_order_items_複数商品(self):
        """複数商品の注文処理"""
        mock_item1 = self._create_mock_menu_item(id="1", name="商品A", price=500, tax_rate=8)
        mock_item2 = self._create_mock_menu_item(id="2", name="商品B", price=1000, tax_rate=10)

        self.mock_repository.find_by_name.side_effect = [mock_item1, mock_item2]

        result = self.order_service.parse_user_order_items(
            [{"item_name": "商品A", "quantity": 2}, {"item_name": "商品B", "quantity": 1}]
        )

        assert result.success
        assert len(result.items) == 2
        # 商品A: 500 * 1.08 = 540、540 * 2 = 1080
        # 商品B: 1000 * 1.10 = 1100
        # 合計: 1080 + 1100 = 2180
        assert result.total_amount == 2180

    def test_parse_user_order_items_品切れ商品(self):
        """品切れ商品の注文"""
        mock_item = self._create_mock_menu_item(sales_state="SOLD_OUT")
        self.mock_repository.find_by_name.return_value = mock_item

        result = self.order_service.parse_user_order_items([{"item_name": "テスト商品", "quantity": 1}])

        assert not result.success
        assert "現在品切れです" in result.message

    def test_parse_user_order_items_単品提供不可(self):
        """単品提供不可商品の注文"""
        mock_item = self._create_mock_menu_item(can_serve_alone=False)
        self.mock_repository.find_by_name.return_value = mock_item

        result = self.order_service.parse_user_order_items([{"item_name": "テスト商品", "quantity": 1}])

        assert not result.success
        assert "単品でのご注文はできません" in result.message

    def test_parse_user_order_items_数量制限超過(self):
        """購入数量制限を超過した注文"""
        mock_item = self._create_mock_menu_item()
        mock_item.limit_of_purchase = 2
        self.mock_repository.find_by_name.return_value = mock_item

        result = self.order_service.parse_user_order_items([{"item_name": "テスト商品", "quantity": 3}])

        assert not result.success
        assert "2個までの購入制限があります" in result.message

    def test_parse_user_order_items_オプション付き注文(self):
        """オプション付き商品の注文"""
        # オプション商品の作成
        option_item = self._create_mock_menu_item(id="opt-1", name="チーズ", price=100, tax_rate=8)

        # オプショングループの作成
        option_group = self._create_mock_option_group(title="トッピング", items=[option_item])

        # メイン商品の作成
        main_item = self._create_mock_menu_item(name="ピザ", price=1000, tax_rate=8, option_groups=[option_group])

        self.mock_repository.find_by_name.return_value = main_item
        self.mock_repository.find_option_in_item.return_value = (option_item, option_group)

        result = self.order_service.parse_user_order_items(
            [{"item_name": "ピザ", "quantity": 1, "options": [{"option_name": "チーズ", "quantity": 1}]}]
        )

        assert result.success
        assert len(result.items) == 1
        assert len(result.items[0].options) == 1
        assert result.items[0].options[0]["option_name"] == "チーズ"
        # ピザ: 1000 * 1.08 = 1080
        # チーズ: 100 * 1.08 = 108
        # 合計: 1080 + 108 = 1188
        assert result.items[0].total_price == 1188

    def test_parse_user_order_items_存在しないオプション(self):
        """存在しないオプションの注文"""
        main_item = self._create_mock_menu_item(name="ピザ", option_groups=[])

        self.mock_repository.find_by_name.return_value = main_item
        self.mock_repository.find_option_in_item.return_value = None

        result = self.order_service.parse_user_order_items(
            [{"item_name": "ピザ", "quantity": 1, "options": [{"option_name": "存在しないトッピング", "quantity": 1}]}]
        )

        assert not result.success
        assert "存在しないトッピングは選択できません" in result.message

    def test_parse_user_order_items_オプション数量超過(self):
        """オプション数量制限を超過した注文"""
        option_item = self._create_mock_menu_item(id="opt-1", name="チーズ")
        option_group = self._create_mock_option_group()
        option_group.quantity["max_same_option"] = 1

        main_item = self._create_mock_menu_item(name="ピザ", option_groups=[option_group])

        self.mock_repository.find_by_name.return_value = main_item
        self.mock_repository.find_option_in_item.return_value = (option_item, option_group)

        result = self.order_service.parse_user_order_items(
            [{"item_name": "ピザ", "quantity": 1, "options": [{"option_name": "チーズ", "quantity": 2}]}]
        )

        assert not result.success
        assert "チーズは最大1個までです" in result.message

    def test_parse_user_order_items_オプショングループ合計超過(self):
        """オプショングループの合計数量制限を超過"""
        # 複数のオプション商品
        option1 = self._create_mock_menu_item(id="opt-1", name="チーズ")
        option2 = self._create_mock_menu_item(id="opt-2", name="ベーコン")

        option_group = self._create_mock_option_group(title="トッピング", items=[option1, option2])
        option_group.quantity["max"] = 2  # グループ全体で最大2個

        main_item = self._create_mock_menu_item(name="ピザ", option_groups=[option_group])

        self.mock_repository.find_by_name.return_value = main_item
        self.mock_repository.find_option_in_item.side_effect = [(option1, option_group), (option2, option_group)]

        result = self.order_service.parse_user_order_items(
            [
                {
                    "item_name": "ピザ",
                    "quantity": 1,
                    "options": [{"option_name": "チーズ", "quantity": 2}, {"option_name": "ベーコン", "quantity": 1}],
                }
            ]
        )

        assert not result.success
        assert "トッピングは最大2個までしか選択できません" in result.message
