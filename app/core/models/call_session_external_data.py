"""通話セッション外部データモデル"""

from dataclasses import dataclass
from typing import Any


@dataclass
class LiveKitData:
    """LiveKit外部システム情報"""

    session_id: str  # LiveKitのセッションID
    room_name: str  # LiveKitのルーム名
    participant_id: str  # 参加者ID

    def to_dict(self) -> dict[str, str]:
        """辞書形式に変換"""
        return {
            "session_id": self.session_id,
            "room_name": self.room_name,
            "participant_id": self.participant_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> "LiveKitData":
        """辞書から生成"""
        return cls(
            session_id=data["session_id"],
            room_name=data["room_name"],
            participant_id=data["participant_id"],
        )


@dataclass
class ExternalData:
    """外部システム情報"""

    livekit: LiveKitData

    def to_dict(self) -> dict[str, Any]:
        """辞書形式に変換"""
        return {"livekit": self.livekit.to_dict()}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExternalData":
        """辞書から生成"""
        return cls(livekit=LiveKitData.from_dict(data["livekit"]))
