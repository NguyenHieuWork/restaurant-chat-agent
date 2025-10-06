"""MenuItemCacheRepositoryのテスト"""

from unittest.mock import Mock

from app.core.infrastructure.repositories.menu_item_cache_repository import MenuItemCacheRepository
from app.core.models.menu import MenuItem, OptionGroup


class TestMenuItemCacheRepository:
    """MenuItemCacheRepositoryのテストクラス"""

    def _create_mock_menu_item(self, id="item-1", name="テスト商品", can_serve_alone=True, option_groups=None):
        """テスト用のMenuItemモックを作成"""
        item = Mock(spec=MenuItem)
        item.id = id
        item.name = name
        item.can_serve_alone = can_serve_alone
        item.option_groups = option_groups or []
        return item

    def _create_mock_option_group(self, items=None):
        """テスト用のOptionGroupモックを作成"""
        group = Mock(spec=OptionGroup)
        group.items = items or []
        return group

    def test_初期化とインデックス構築(self):
        """初期化時に商品インデックスが構築される"""
        items = [
            self._create_mock_menu_item(id="1", name="商品A"),
            self._create_mock_menu_item(id="2", name="商品B"),
        ]

        repository = MenuItemCacheRepository(items)

        assert len(repository.menu_items) == 2
        assert len(repository.item_by_name) == 2
        assert repository.item_by_name["商品A"].id == "1"
        assert repository.item_by_name["商品B"].id == "2"

    def test_階層構造の商品インデックス構築(self):
        """オプション商品も含めた階層構造のインデックス構築"""
        # オプション商品
        option_item = self._create_mock_menu_item(id="opt-1", name="トッピングA")

        # オプショングループ
        option_group = self._create_mock_option_group(items=[option_item])

        # メイン商品
        main_item = self._create_mock_menu_item(id="main-1", name="メイン商品", option_groups=[option_group])

        repository = MenuItemCacheRepository([main_item])

        # メイン商品とオプション商品の両方がインデックスに含まれる
        assert len(repository.item_by_name) == 2
        assert "メイン商品" in repository.item_by_name
        assert "トッピングA" in repository.item_by_name

    def test_find_by_name_存在する商品(self):
        """商品名での検索（存在する場合）"""
        items = [
            self._create_mock_menu_item(id="1", name="唐揚げ弁当"),
            self._create_mock_menu_item(id="2", name="焼き肉弁当"),
        ]

        repository = MenuItemCacheRepository(items)
        result = repository.find_by_name("唐揚げ弁当")

        assert result is not None
        assert result.id == "1"
        assert result.name == "唐揚げ弁当"

    def test_find_by_name_存在しない商品(self):
        """商品名での検索（存在しない場合）"""
        items = [self._create_mock_menu_item(id="1", name="唐揚げ弁当")]

        repository = MenuItemCacheRepository(items)
        result = repository.find_by_name("存在しない商品")

        assert result is None

    def test_find_by_keyword_単品提供可能のみ(self):
        """キーワード検索（単品提供可能商品のみ）"""
        items = [
            self._create_mock_menu_item(id="1", name="唐揚げ弁当", can_serve_alone=True),
            self._create_mock_menu_item(id="2", name="唐揚げ単品", can_serve_alone=False),
            self._create_mock_menu_item(id="3", name="焼き肉弁当", can_serve_alone=True),
        ]

        repository = MenuItemCacheRepository(items)
        results = repository.find_by_keyword("唐揚げ", only_standalone=True)

        assert len(results) == 1
        assert results[0].name == "唐揚げ弁当"

    def test_find_by_keyword_すべての商品(self):
        """キーワード検索（すべての商品）"""
        items = [
            self._create_mock_menu_item(id="1", name="唐揚げ弁当", can_serve_alone=True),
            self._create_mock_menu_item(id="2", name="唐揚げ単品", can_serve_alone=False),
            self._create_mock_menu_item(id="3", name="焼き肉弁当", can_serve_alone=True),
        ]

        repository = MenuItemCacheRepository(items)
        results = repository.find_by_keyword("唐揚げ", only_standalone=False)

        assert len(results) == 2
        assert any(item.name == "唐揚げ弁当" for item in results)
        assert any(item.name == "唐揚げ単品" for item in results)

    def test_find_by_keyword_マッチなし(self):
        """キーワード検索（マッチなし）"""
        items = [
            self._create_mock_menu_item(id="1", name="唐揚げ弁当"),
            self._create_mock_menu_item(id="2", name="焼き肉弁当"),
        ]

        repository = MenuItemCacheRepository(items)
        results = repository.find_by_keyword("カレー", only_standalone=True)

        assert len(results) == 0

    def test_get_all_items(self):
        """すべての商品を取得"""
        items = [
            self._create_mock_menu_item(id="1", name="商品A"),
            self._create_mock_menu_item(id="2", name="商品B"),
            self._create_mock_menu_item(id="3", name="商品C"),
        ]

        repository = MenuItemCacheRepository(items)
        all_items = repository.get_all_items()

        assert len(all_items) == 3
        assert all_items == items

    def test_find_option_in_item_存在するオプション(self):
        """商品内のオプション検索（存在する場合）"""
        # オプション商品
        option1 = self._create_mock_menu_item(id="opt-1", name="チーズ")
        option2 = self._create_mock_menu_item(id="opt-2", name="ベーコン")

        # オプショングループ
        option_group = self._create_mock_option_group(items=[option1, option2])

        # メイン商品
        main_item = self._create_mock_menu_item(id="main-1", name="ピザ", option_groups=[option_group])

        repository = MenuItemCacheRepository([main_item])
        result = repository.find_option_in_item(main_item, "チーズ")

        assert result is not None
        option_item, found_group = result
        assert option_item.name == "チーズ"
        assert found_group == option_group

    def test_find_option_in_item_存在しないオプション(self):
        """商品内のオプション検索（存在しない場合）"""
        option1 = self._create_mock_menu_item(id="opt-1", name="チーズ")
        option_group = self._create_mock_option_group(items=[option1])
        main_item = self._create_mock_menu_item(id="main-1", name="ピザ", option_groups=[option_group])

        repository = MenuItemCacheRepository([main_item])
        result = repository.find_option_in_item(main_item, "マヨネーズ")

        assert result is None

    def test_find_option_in_item_複数グループ(self):
        """複数のオプショングループから検索"""
        # オプション商品
        cheese = self._create_mock_menu_item(id="opt-1", name="チーズ")
        large = self._create_mock_menu_item(id="opt-2", name="大盛り")

        # オプショングループ
        topping_group = self._create_mock_option_group(items=[cheese])
        size_group = self._create_mock_option_group(items=[large])

        # メイン商品
        main_item = self._create_mock_menu_item(id="main-1", name="ラーメン", option_groups=[topping_group, size_group])

        repository = MenuItemCacheRepository([main_item])

        # 各グループから正しく検索できる
        result1 = repository.find_option_in_item(main_item, "チーズ")
        assert result1 is not None
        assert result1[0].name == "チーズ"

        result2 = repository.find_option_in_item(main_item, "大盛り")
        assert result2 is not None
        assert result2[0].name == "大盛り"

    def test_深度制限による無限ループ防止(self):
        """深度制限により無限ループを防ぐ"""
        # 循環参照を作る（実際の実装では起こらないが、安全性のテスト）
        items = []

        # 7階層の深いネストを作る
        current_item = self._create_mock_menu_item(id="deep-7", name="深層7")

        for i in range(6, 0, -1):
            group = self._create_mock_option_group(items=[current_item])
            current_item = self._create_mock_menu_item(id=f"deep-{i}", name=f"深層{i}", option_groups=[group])

        items.append(current_item)

        # エラーなく初期化できることを確認
        repository = MenuItemCacheRepository(items)

        # 深度6までの商品はインデックスに含まれる（depth > 5なので深度5まで処理される）
        assert "深層1" in repository.item_by_name
        assert "深層2" in repository.item_by_name
        assert "深層3" in repository.item_by_name
        assert "深層4" in repository.item_by_name
        assert "深層5" in repository.item_by_name
        assert "深層6" in repository.item_by_name
        # 深度7の商品はインデックスに含まれない（深度制限により）
        assert "深層7" not in repository.item_by_name
