import logging
import sys

from app.core.config.settings import Settings


def setup_logging(settings: Settings) -> None:
    """アプリケーション全体のログ設定"""

    # ログフォーマットの選択
    if settings.log_format.lower() == "json":
        log_format = '{"time":"%(asctime)s","name":"%(name)s","level":"%(levelname)s","message":"%(message)s"}'
    else:
        # デフォルトはテキスト形式
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    logging.basicConfig(level=getattr(logging, settings.log_level), format=log_format, stream=sys.stdout)

    # デフォルトでsession_idを設定（型チェッカーの警告を回避）
    setattr(logging.LogRecord, "session_id", "no-session")


class SessionLoggerAdapter(logging.LoggerAdapter):
    """セッションIDを自動的に付与するアダプター"""

    def __init__(self, logger: logging.Logger, session_id: str | None = None):
        super().__init__(logger, {"session_id": session_id or "no-session"})

    def process(self, msg, kwargs):
        # recordにsession_idを追加
        extra = kwargs.get("extra", {})
        extra.update(self.extra)
        kwargs["extra"] = extra
        return f"[{self.extra['session_id']}] {msg}", kwargs
