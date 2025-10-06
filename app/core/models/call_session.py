"""通話セッション記録用のデータモデル"""

from dataclasses import dataclass
from enum import Enum
from typing import Any


class ConversationState(str, Enum):
    """会話の最終状態"""

    # 正常終了
    ORDER_COMPLETED = "ORDER_COMPLETED"  # 注文が正常に完了
    CONVERSATION_COMPLETED = "CONVERSATION_COMPLETED"  # 会話完了（注文なし）
    TRANSFERRED = "TRANSFERRED"  # 店舗へ電話転送

    # タイムアウト終了
    INACTIVITY_TIMEOUT = "INACTIVITY_TIMEOUT"  # 無活動タイムアウト
    GLOBAL_TIMEOUT = "GLOBAL_TIMEOUT"  # グローバルタイムアウト

    # エラー終了
    SYSTEM_ERROR = "SYSTEM_ERROR"  # システムエラー
    USER_DISCONNECTED = "USER_DISCONNECTED"  # ユーザーが切断

    # その他
    CANCELLED = "CANCELLED"  # その他のキャンセル
    UNKNOWN = "UNKNOWN"  # 不明

    # 後方互換性のため残す（非推奨）
    COMPLETED = "COMPLETED"  # 旧：注文完了
    FAILED = "FAILED"  # 旧：失敗


class SpeakerType(str, Enum):
    """発話者種別"""

    AI = "ai"  # AIエージェント
    CUSTOMER = "customer"  # 顧客


@dataclass
class CallSession:
    """通話セッション情報"""

    session_id: str  # 通話識別子（UUID形式）
    auth_store_id: int  # 店舗ID（店舗の電話番号はここから特定可能）
    caller_phone_number: str  # 発信番号
    created_at: str  # 作成時刻（ISO8601形式）
    phone_time_seconds: int  # 電話秒数
    conversation_state: ConversationState  # 会話の最終状態
    external_data: dict[str, Any]  # LiveKit等の外部システム情報
    updated_at: str  # 更新時刻（ISO8601形式）
    recording_data_url: str | None = None  # 録音音声データのURL（将来実装用）
    customer_name: str | None = None  # 注文者名前（カタカナ）

    def to_dynamodb_item(self) -> dict[str, Any]:
        """DynamoDB用のアイテムに変換"""
        item = {
            "session_id": self.session_id,
            "auth_store_id": self.auth_store_id,
            "caller_phone_number": self.caller_phone_number,
            "created_at": self.created_at,
            "phone_time_seconds": self.phone_time_seconds,
            "conversation_state": self.conversation_state.value,
            "external_data": self.external_data,
            "updated_at": self.updated_at,
        }
        if self.recording_data_url:
            item["recording_data_url"] = self.recording_data_url
        if self.customer_name:
            item["customer_name"] = self.customer_name
        return item

    @classmethod
    def from_dynamodb_item(cls, item: dict[str, Any]) -> "CallSession":
        """DynamoDBアイテムから生成"""
        return cls(
            session_id=item["session_id"],
            auth_store_id=item["auth_store_id"],
            caller_phone_number=item["caller_phone_number"],
            created_at=item["created_at"],
            phone_time_seconds=item["phone_time_seconds"],
            conversation_state=ConversationState(item["conversation_state"]),
            external_data=item["external_data"],
            updated_at=item["updated_at"],
            recording_data_url=item.get("recording_data_url"),
            customer_name=item.get("customer_name"),
        )


@dataclass
class ConversationHistory:
    """会話履歴情報"""

    session_id: str  # 通話識別子
    timestamp: str  # 発話時刻（ISO8601形式）
    speaker_type: SpeakerType  # 発話者種別
    transcript: str  # 発話内容テキスト

    def to_dynamodb_item(self) -> dict[str, Any]:
        """DynamoDB用のアイテムに変換"""
        return {
            "session_id": self.session_id,
            "timestamp": self.timestamp,
            "speaker_type": self.speaker_type.value,
            "transcript": self.transcript,
        }

    @classmethod
    def from_dynamodb_item(cls, item: dict[str, Any]) -> "ConversationHistory":
        """DynamoDBアイテムから生成"""
        return cls(
            session_id=item["session_id"],
            timestamp=item["timestamp"],
            speaker_type=SpeakerType(item["speaker_type"]),
            transcript=item["transcript"],
        )
