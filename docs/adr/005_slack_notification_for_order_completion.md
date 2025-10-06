# ADR-005: 注文完了時のSlack通知実装（暫定）

## ステータス
暫定

## コンテキスト
飲食店電話注文受付システムにおいて、本来は注文内容をDynamoDBに保存する機能が必要であるが、現在その機能が実装されていない。

社内で音声認識の精度テストを行う際、AIエージェントが注文内容を正しく認識・解釈できているかを確認する手段が必要である。テスト担当者がリアルタイムで注文内容を確認できなければ、音声認識の問題を迅速に特定・改善することができない。

暫定的な解決策として、注文完了時にSlackに注文内容を通知する機能を実装する。この機能により、テスト担当者は注文内容をSlackチャンネルで即座に確認でき、音声認識の精度を評価できる。

**重要：この機能は暫定的なもので、正式な注文保存機能が実装された後は削除される可能性が高い。**

## 決定事項

### 1. 実装方針
暫定的な実装として、以下の最小限の構成で実装する：

- **シンプルな実装**：テスト用途に特化し、過度な抽象化は避ける
- **既存コードへの影響最小化**：エージェントのセッション終了時に通知を送信
- **エラーの無視**：Slack通知の失敗は注文処理に影響させない
- **削除しやすい構造**：将来的な削除を前提とした疎結合な実装

### 2. 実装構成

#### ディレクトリ構成（最小限）
```
app/
├── core/
│   └── services/
│       └── slack_notification_service.py  # Slack通知サービス（暫定実装）
```

#### Slack通知サービス
```python
# app/core/services/slack_notification_service.py
import json
import logging
from typing import Optional, List
import httpx
from app.core.models.session import SessionUserData
from app.core.models.menu import OrderItem

logger = logging.getLogger(__name__)

class SlackNotificationService:
    """暫定的なSlack通知サービス（テスト用）"""
    
    def __init__(self, webhook_url: Optional[str] = None, channel_name: Optional[str] = None):
        """
        Args:
            webhook_url: Slack Incoming Webhook URL
            channel_name: 通知先チャンネル名（オプション）
        """
        self.webhook_url = webhook_url
        self.channel_name = channel_name
        self.enabled = bool(webhook_url)
        
    async def send_test_order_notification(
        self, 
        userdata: SessionUserData,
        store_name: str
    ) -> None:
        """テスト用に注文内容をSlackに通知（エラーは無視）
        
        Args:
            userdata: セッションユーザーデータ
            store_name: 店舗名
        """
        if not self.enabled or not userdata.order_items:
            return
            
        try:
            message = self._format_test_message(userdata, store_name)
            
            payload = {"text": message, "mrkdwn": True}
            if self.channel_name:
                payload["channel"] = self.channel_name
                
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(
                    self.webhook_url,
                    json=payload
                )
                
            logger.info(f"Test notification sent for session {userdata.session_id}")
            
        except Exception as e:
            # エラーは無視（テスト用なので）
            logger.debug(f"Failed to send test notification: {e}")
    
    def _format_test_message(self, userdata: SessionUserData, store_name: str) -> str:
        """テスト用メッセージをフォーマット"""
        items_text = []
        for item in userdata.order_items:
            item_line = f"・{item.item_name} × {item.quantity}"
            if item.options:
                for opt in item.options:
                    item_line += f"\n  └ {opt[1]} × {opt[3]}"
            items_text.append(item_line)
        
        return f"""
🧪 *[テスト] 注文内容確認*

*セッションID:* `{userdata.session_id}`
*店舗:* {store_name}
*発信番号:* {userdata.phone_number or "不明"}
*受取時間:* {userdata.order_datetime_display}

*注文内容:*
{chr(10).join(items_text)}

*合計金額:* ¥{userdata.total_amount:,}
"""
```

### 3. SessionUserDataモデルの拡張

```python
# app/core/models/session.py に追加
@dataclass
class SessionUserData:
    # ... 既存のフィールド ...
    
    # 注文確定フラグ（暫定）
    order_confirmed: bool = False
```

### 4. confirm_order関数の修正

```python
# app/agents/phone_order_agent.py の修正
@function_tool(
    name="confirm_order",
    description="注文内容を確定し、最終処理を行う",
)
async def confirm_order(self) -> dict:
    """注文を確定する"""
    # ... 既存のバリデーション処理 ...
    
    # 注文確定フラグを設定（暫定）
    self.userdata.order_confirmed = True
    
    self.logger.info(
        f"Order confirmed: {len(self.userdata.order_items)} items, "
        f"total: {self.userdata.total_amount}, "
        f"pickup: {self.userdata.order_datetime_display}"
    )
    
    return {
        "success": True,
        "message": "注文を確定しました",
    }
```

### 5. SessionManagerへの統合

```python
# app/session/session_manager.py の修正
import asyncio
from app.core.services.slack_notification_service import SlackNotificationService

class SessionManager:
    def __init__(self, ctx: JobContext, settings: Settings):
        # ... 既存のコード ...
        
        # Slack通知サービスの初期化（暫定）
        self.slack_service = SlackNotificationService(
            webhook_url=settings.slack_webhook_url,
            channel_name=settings.slack_channel_name
        )
    
    async def _on_session_end(self) -> None:
        """セッション終了時の処理（既存のメソッドを拡張）"""
        # ... 既存のコード ...
        
        # 注文が確定している場合のみテスト用Slack通知（fire-and-forget）
        if self.userdata and self.userdata.order_confirmed:
            asyncio.create_task(
                self.slack_service.send_test_order_notification(
                    self.userdata,
                    self.userdata.store_info.name
                )
            )
```

### 6. 設定の追加

```python
# app/core/config/settings.py に追加
class Settings(BaseSettings):
    # ... 既存の設定 ...
    
    # Slack通知設定（暫定）
    slack_webhook_url: Optional[str] = None
    slack_channel_name: Optional[str] = None
```

### 7. 環境変数設定

```bash
# .env ファイル
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/xxx/xxx/xxx  # テスト用
SLACK_CHANNEL_NAME=#test-ai-call-orders  # オプション：チャンネル名を指定可能
```

## 理由

1. **テスト目的に特化**
   - 音声認識の精度確認が主目的
   - 本番運用を想定しない暫定実装
   - 将来的な削除を前提とした設計

2. **最小限の実装**
   - 過度な抽象化を避け、シンプルに実装
   - 既存システムへの影響を最小化
   - 削除時の影響範囲を限定

3. **エラーの無視**
   - Slack通知の失敗が電話応対に影響しない
   - テスト用途なので厳密なエラーハンドリング不要
   - ログレベルをdebugにして本番ログを汚染しない

4. **Fire-and-forget方式**
   - asyncio.create_taskで非同期実行
   - 通話終了処理をブロックしない
   - 結果を待たない

## 結果

この暫定実装により：

1. **音声認識テストの効率化**
   - テスト担当者がSlackで注文内容を即座に確認可能
   - 音声認識の問題を迅速に特定

2. **既存システムへの影響なし**
   - 最小限の変更で実装
   - エラーが発生しても本体処理は継続

3. **容易な削除**
   - 1ファイルの追加と2箇所の修正のみ
   - 正式な注文保存機能実装時に簡単に削除可能

## 代替案

1. **ログファイルへの出力**
   - 却下理由：リアルタイム性に欠ける、テスト担当者がアクセスしづらい

2. **専用のWebダッシュボード**
   - 却下理由：暫定実装には過剰、開発工数が大きい

3. **DynamoDBへの保存**
   - 却下理由：正式実装として行うべき、暫定対応には不適切

## 注意事項

1. **セキュリティ**
   - Webhook URLは環境変数で管理
   - テスト環境でのみ使用
   - 本番環境では無効化

2. **メンテナンス**
   - この機能は暫定的なもの
   - 正式な注文保存機能実装時に削除予定
   - コード内にTODOコメントで暫定実装であることを明記

3. **スケーラビリティ**
   - 大量の注文には対応しない想定
   - あくまでテスト用途に限定