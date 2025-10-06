from functools import lru_cache

from .settings import Settings


@lru_cache
def get_settings() -> Settings:
    """設定のシングルトンインスタンスを取得

    アプリケーション起動時に一度だけ環境変数を読み込み、
    以降はキャッシュされたインスタンスを返す
    """
    return Settings()  # type: ignore[call-arg]
