"""メニューキャッシュリポジトリのインターフェース"""

from abc import ABC, abstractmethod

from app.core.models.menu import MenuItem, OptionGroup


class IMenuItemCacheRepository(ABC):
    """キャッシュからメニューデータを取得するリポジトリのインターフェース"""

    @abstractmethod
    def find_by_name(self, name: str) -> MenuItem | None:
        """商品名で商品を検索

        Args:
            name: 商品名

        Returns:
            見つかった商品、見つからない場合はNone
        """
        pass

    @abstractmethod
    def find_by_keyword(self, keyword: str, only_standalone: bool = True) -> list[MenuItem]:
        """キーワードで商品を検索

        Args:
            keyword: 検索キーワード
            only_standalone: 単品提供可能な商品のみを対象にするか

        Returns:
            マッチした商品のリスト
        """
        pass

    @abstractmethod
    def find_option_in_item(self, menu_item: MenuItem, option_name: str) -> tuple[MenuItem, OptionGroup] | None:
        """商品内のオプションを検索

        Args:
            menu_item: 検索対象の商品
            option_name: オプション名

        Returns:
            (オプション商品, 所属グループ) のタプル、見つからない場合はNone
        """
        pass

    @abstractmethod
    def get_all_items(self) -> list[MenuItem]:
        """すべての商品を取得

        Returns:
            すべての商品のリスト
        """
        pass
