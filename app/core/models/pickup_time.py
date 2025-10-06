"""受取時間関連のデータモデル"""

from dataclasses import dataclass
from typing import Literal


@dataclass
class PickupTimeInterpretation:
    """LLMが解釈した受取時間情報"""

    date: str  # YYYY-MM-DD形式
    time: str  # HH:MM形式
    needs_clarification: bool
    interpretation_type: Literal["absolute", "suggestion_request"]
    clarification_message: str | None = None  # 曖昧な場合の確認メッセージ
