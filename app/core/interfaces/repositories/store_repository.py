"""店舗情報リポジトリのインターフェース定義"""

from abc import ABC, abstractmethod

from app.core.models.store import AiCallStore


class StoreRepository(ABC):
    """店舗情報リポジトリのインターフェース"""

    @abstractmethod
    async def get_store_by_phone(self, called_phone_number: str) -> AiCallStore | None:
        """電話番号で店舗情報を取得"""
        pass

    @abstractmethod
    async def get_store_by_id(self, auth_store_id: int) -> AiCallStore | None:
        """店舗IDで店舗情報を取得"""
        pass
