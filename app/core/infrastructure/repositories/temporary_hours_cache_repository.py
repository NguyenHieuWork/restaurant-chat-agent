"""臨時営業時間リポジトリの実装"""

from app.core.interfaces.repositories.temporary_hours_repository import ITemporaryHoursRepository
from app.core.models.store import TemporaryHours


class TemporaryHoursCacheRepository(ITemporaryHoursRepository):
    """臨時営業時間データのキャッシュリポジトリ実装"""

    def __init__(self, store_id: str, temporary_hours: list[TemporaryHours] | None = None):
        """
        Args:
            store_id: 店舗ID
            temporary_hours: 初期臨時営業時間データ
        """
        self._temp_hours_cache: dict[str, list[TemporaryHours]] = {}

        # 初期データがあればキャッシュに格納
        if temporary_hours is not None:
            self._temp_hours_cache[store_id] = temporary_hours

    def get_temporary_hours_by_store_id(self, delivery_store_id: str) -> list[TemporaryHours]:
        """店舗IDから臨時営業時間一覧を取得"""
        return self._temp_hours_cache.get(delivery_store_id, []).copy()
