"""MenuCacheRepositoryのテスト"""

import pytest

from app.core.infrastructure.repositories.menu_cache_repository import MenuCacheRepository
from app.core.models.enums import DayOfWeek
from app.core.models.store import Menu, Period


class TestMenuCacheRepository:
    """MenuCacheRepositoryのテストクラス"""

    @pytest.fixture
    def mock_menus(self):
        """テスト用メニューデータ"""
        return [
            Menu(
                id="menu1",
                name="ランチメニュー",
                day_of_week_periods={
                    DayOfWeek.MONDAY: [
                        Period(start_time="11:00", end_time="14:00"),
                        Period(start_time="17:00", end_time="21:00"),
                    ],
                    DayOfWeek.TUESDAY: [
                        Period(start_time="11:00", end_time="14:00"),
                    ],
                },
            ),
            Menu(
                id="menu2",
                name="ディナーメニュー",
                day_of_week_periods={
                    DayOfWeek.MONDAY: [
                        Period(start_time="17:00", end_time="22:00"),
                    ]
                },
            ),
        ]

    def test_init_with_menus(self, mock_menus):
        """初期化 - メニューデータあり"""
        repo = MenuCacheRepository(store_id="store1", menus=mock_menus)

        assert "store1" in repo._menu_cache
        assert len(repo._menu_cache["store1"]) == 2
        assert repo._menu_cache["store1"][0].name == "ランチメニュー"
        assert repo._menu_cache["store1"][1].name == "ディナーメニュー"

    def test_init_without_menus(self):
        """初期化 - メニューデータなし"""
        repo = MenuCacheRepository(store_id="store1", menus=None)

        assert repo._menu_cache == {}

    def test_init_with_empty_menus(self):
        """初期化 - 空のメニューリスト"""
        repo = MenuCacheRepository(store_id="store1", menus=[])

        assert "store1" in repo._menu_cache
        assert repo._menu_cache["store1"] == []

    def test_get_menus_by_store_id_found(self, mock_menus):
        """店舗IDでメニュー取得 - 見つかった場合"""
        repo = MenuCacheRepository(store_id="store1", menus=mock_menus)

        result = repo.get_menus_by_store_id("store1")
        assert len(result) == 2
        assert result[0].id == "menu1"
        assert result[1].id == "menu2"

    def test_get_menus_by_store_id_not_found(self, mock_menus):
        """店舗IDでメニュー取得 - 見つからない場合"""
        repo = MenuCacheRepository(store_id="store1", menus=mock_menus)

        result = repo.get_menus_by_store_id("store999")
        assert result == []

    def test_get_menus_by_store_id_empty_cache(self):
        """店舗IDでメニュー取得 - 空のキャッシュ"""
        repo = MenuCacheRepository(store_id="store1", menus=None)

        result = repo.get_menus_by_store_id("store1")
        assert result == []

    def test_multiple_stores(self):
        """複数店舗のデータ管理"""
        menus1 = [
            Menu(
                id="menu1",
                name="店舗1メニュー",
                day_of_week_periods={},
            )
        ]
        menus2 = [
            Menu(
                id="menu2",
                name="店舗2メニュー",
                day_of_week_periods={},
            )
        ]

        # 最初の店舗
        repo = MenuCacheRepository(store_id="store1", menus=menus1)

        # 2番目の店舗を手動で追加（実際の使用では通常1店舗のみ）
        repo._menu_cache["store2"] = menus2

        # それぞれの店舗のメニューを取得
        result1 = repo.get_menus_by_store_id("store1")
        result2 = repo.get_menus_by_store_id("store2")

        assert len(result1) == 1
        assert result1[0].name == "店舗1メニュー"
        assert len(result2) == 1
        assert result2[0].name == "店舗2メニュー"

    def test_cache_isolation(self, mock_menus):
        """キャッシュの独立性 - 返されたリストの変更が内部キャッシュに影響しない"""
        repo = MenuCacheRepository(store_id="store1", menus=mock_menus)

        # メニューを取得
        result = repo.get_menus_by_store_id("store1")
        original_length = len(result)

        # 返されたリストを変更
        result.clear()

        # 再度取得して、内部キャッシュが変更されていないことを確認
        result2 = repo.get_menus_by_store_id("store1")
        assert len(result2) == original_length

    def test_day_of_week_periods_structure(self, mock_menus):
        """曜日別営業時間の構造確認"""
        repo = MenuCacheRepository(store_id="store1", menus=mock_menus)

        menus = repo.get_menus_by_store_id("store1")
        menu1 = menus[0]

        # 月曜日の営業時間
        monday_periods = menu1.day_of_week_periods[DayOfWeek.MONDAY]
        assert len(monday_periods) == 2
        assert monday_periods[0].start_time == "11:00"
        assert monday_periods[0].end_time == "14:00"
        assert monday_periods[1].start_time == "17:00"
        assert monday_periods[1].end_time == "21:00"

        # 火曜日の営業時間
        tuesday_periods = menu1.day_of_week_periods[DayOfWeek.TUESDAY]
        assert len(tuesday_periods) == 1
