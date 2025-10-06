"""臨時営業時間リポジトリのインターフェース定義"""

from abc import ABC, abstractmethod

from app.core.models.store import TemporaryHours


class ITemporaryHoursRepository(ABC):
    """臨時営業時間データリポジトリのインターフェース"""

    @abstractmethod
    def get_temporary_hours_by_store_id(self, delivery_store_id: str) -> list[TemporaryHours]:
        """店舗IDから臨時営業時間一覧を取得

        Args:
            delivery_store_id: 配送店舗ID

        Returns:
            臨時営業時間のリスト
        """
        pass
