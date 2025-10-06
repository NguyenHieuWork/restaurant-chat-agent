"""メニューリポジトリのインターフェース定義"""

from abc import ABC, abstractmethod

from app.core.models.store import Menu


class IMenuRepository(ABC):
    """メニューデータリポジトリのインターフェース"""

    @abstractmethod
    def get_menus_by_store_id(self, delivery_store_id: str) -> list[Menu]:
        """店舗IDからメニュー一覧を取得

        Args:
            delivery_store_id: 配送店舗ID

        Returns:
            メニューのリスト
        """
        pass
