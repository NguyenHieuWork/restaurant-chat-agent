from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """アプリケーション全体の設定

    プロセス起動時に環境変数から一括で読み込み、
    型検証とバリデーションを行う
    """

    # アプリケーション基本設定
    app_name: str = "restaurant-phone-agent"
    app_env: str = "development"
    log_level: str = "INFO"
    log_format: str = "text"  # "text" or "json"

    # LiveKit設定
    livekit_url: str
    livekit_api_key: str
    livekit_api_secret: str

    # AWS設定
    aws_region: str = "ap-northeast-1"
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    dynamodb_table_name: str = "restaurant-phone-agent"
    dynamodb_endpoint_url: str | None = "http://localhost:8000"

    # DynamoDB Table Names
    dynamodb_table_stores: str = "ai_call_stores"
    dynamodb_table_sessions: str = "ai_call_sessions"
    dynamodb_table_conversations: str = "ai_call_conversations"

    # Google LLM設定
    google_llm_model_router_agent: str = "gemini-2.5-flash"
    google_llm_model_phone_order_agent: str = "gemini-2.5-flash"

    # Google TTS設定
    google_tts_voice_name: str = "ja-JP-Standard-B"
    google_application_credentials: str

    # Deepgram設定
    deepgram_api_key: str
    deepgram_model: str = "nova-2-general"

    # LiveKit TTS設定
    livekit_tts_speed: float = 1.0

    # Slack通知設定（暫定）
    slack_webhook_url: str | None = None
    slack_channel_name: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="allow",  # 追加の環境変数を許可
    )
