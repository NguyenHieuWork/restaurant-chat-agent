"""TemporaryHoursCacheRepositoryのテスト"""

import pytest

from app.core.infrastructure.repositories.temporary_hours_cache_repository import TemporaryHoursCacheRepository
from app.core.models.store import TemporaryHours


class TestTemporaryHoursCacheRepository:
    """TemporaryHoursCacheRepositoryのテストクラス"""

    @pytest.fixture
    def mock_temporary_hours(self):
        """テスト用臨時営業時間データ"""
        return [
            TemporaryHours(
                id="temp1",
                start_time="2024-01-01T10:00:00",
                end_time="2024-01-01T15:00:00",
                is_closed=False,
            ),
            TemporaryHours(
                id="temp2",
                start_time="2024-01-02T00:00:00",
                end_time="2024-01-02T23:59:59",
                is_closed=True,
            ),
            TemporaryHours(
                id="temp3",
                start_time="2024-01-03T11:00:00",
                end_time="2024-01-03T20:00:00",
                is_closed=False,
            ),
        ]

    def test_init_with_temporary_hours(self, mock_temporary_hours):
        """初期化 - 臨時営業時間データあり"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=mock_temporary_hours)

        assert "store1" in repo._temp_hours_cache
        assert len(repo._temp_hours_cache["store1"]) == 3
        assert repo._temp_hours_cache["store1"][0].id == "temp1"
        assert repo._temp_hours_cache["store1"][1].id == "temp2"
        assert repo._temp_hours_cache["store1"][2].id == "temp3"

    def test_init_without_temporary_hours(self):
        """初期化 - 臨時営業時間データなし"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=None)

        assert repo._temp_hours_cache == {}

    def test_init_with_empty_temporary_hours(self):
        """初期化 - 空の臨時営業時間リスト"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=[])

        assert "store1" in repo._temp_hours_cache
        assert repo._temp_hours_cache["store1"] == []

    def test_get_temporary_hours_by_store_id_found(self, mock_temporary_hours):
        """店舗IDで臨時営業時間取得 - 見つかった場合"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=mock_temporary_hours)

        result = repo.get_temporary_hours_by_store_id("store1")
        assert len(result) == 3
        assert result[0].id == "temp1"
        assert result[1].id == "temp2"
        assert result[2].id == "temp3"

    def test_get_temporary_hours_by_store_id_not_found(self, mock_temporary_hours):
        """店舗IDで臨時営業時間取得 - 見つからない場合"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=mock_temporary_hours)

        result = repo.get_temporary_hours_by_store_id("store999")
        assert result == []

    def test_get_temporary_hours_by_store_id_empty_cache(self):
        """店舗IDで臨時営業時間取得 - 空のキャッシュ"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=None)

        result = repo.get_temporary_hours_by_store_id("store1")
        assert result == []

    def test_is_closed_flag(self, mock_temporary_hours):
        """休業フラグの確認"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=mock_temporary_hours)

        hours = repo.get_temporary_hours_by_store_id("store1")

        # temp1: 営業時間変更（休業ではない）
        assert hours[0].is_closed is False
        assert hours[0].start_time == "2024-01-01T10:00:00"
        assert hours[0].end_time == "2024-01-01T15:00:00"

        # temp2: 休業日
        assert hours[1].is_closed is True
        assert hours[1].start_time == "2024-01-02T00:00:00"
        assert hours[1].end_time == "2024-01-02T23:59:59"

        # temp3: 営業時間変更（休業ではない）
        assert hours[2].is_closed is False

    def test_multiple_stores(self):
        """複数店舗のデータ管理"""
        hours1 = [
            TemporaryHours(
                id="temp1",
                start_time="2024-01-01T10:00:00",
                end_time="2024-01-01T15:00:00",
                is_closed=False,
            )
        ]
        hours2 = [
            TemporaryHours(
                id="temp2",
                start_time="2024-01-02T00:00:00",
                end_time="2024-01-02T23:59:59",
                is_closed=True,
            )
        ]

        # 最初の店舗
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=hours1)

        # 2番目の店舗を手動で追加（実際の使用では通常1店舗のみ）
        repo._temp_hours_cache["store2"] = hours2

        # それぞれの店舗の臨時営業時間を取得
        result1 = repo.get_temporary_hours_by_store_id("store1")
        result2 = repo.get_temporary_hours_by_store_id("store2")

        assert len(result1) == 1
        assert result1[0].id == "temp1"
        assert result1[0].is_closed is False

        assert len(result2) == 1
        assert result2[0].id == "temp2"
        assert result2[0].is_closed is True

    def test_cache_isolation(self, mock_temporary_hours):
        """キャッシュの独立性 - 返されたリストの変更が内部キャッシュに影響しない"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=mock_temporary_hours)

        # 臨時営業時間を取得
        result = repo.get_temporary_hours_by_store_id("store1")
        original_length = len(result)

        # 返されたリストを変更
        result.clear()

        # 再度取得して、内部キャッシュが変更されていないことを確認
        result2 = repo.get_temporary_hours_by_store_id("store1")
        assert len(result2) == original_length

    def test_date_time_format(self, mock_temporary_hours):
        """日時フォーマットの確認"""
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=mock_temporary_hours)

        hours = repo.get_temporary_hours_by_store_id("store1")

        # ISO形式の日時が正しく保存されているか確認
        assert hours[0].start_time == "2024-01-01T10:00:00"
        assert hours[0].end_time == "2024-01-01T15:00:00"

        # 一日中の表現（休業日）
        assert hours[1].start_time == "2024-01-02T00:00:00"
        assert hours[1].end_time == "2024-01-02T23:59:59"

    def test_no_temporary_hours_scenario(self):
        """臨時営業時間が設定されていないシナリオ"""
        # 臨時営業時間なしでリポジトリを初期化
        repo = TemporaryHoursCacheRepository(store_id="store1", temporary_hours=[])

        # 空のリストが返されることを確認
        result = repo.get_temporary_hours_by_store_id("store1")
        assert result == []
        assert isinstance(result, list)
