# ADR-006: 注文者名前取得機能の実装

## ステータス
承認済み

## コンテキスト
現在の電話注文システムでは、注文者の名前を取得していない。店舗での商品受取時に、注文者を特定する手段が電話番号のみとなっており、複数の注文が重なった場合に混乱が生じる可能性がある。

そのため、注文者が自分の名前を伝え、商品受取時に名前を告げて受け取れるようにする機能の追加が必要となった。

### 要件
1. 注文者はbotに名前を聞かれる
2. 注文者は名前を発言すると、botから復唱される
3. 注文者は名前の訂正ができる
4. 名前の確認は最終確認の直前に行う
5. 発話文章：
   - 名前の確認をする際の発話内容: 「恐れ入りますが、受け取りの際に使うお名前をお聞かせください」
   - 名前の復唱する際の発話内容: 「[お客様の名前]様でよろしいですか？」
6. 注文者の名前はai_call_sessionsテーブルにcustomer_nameというカラム名で保存する
7. 受け取り時間・商品・注文者の名前が確定しない限り、注文の確定はできない

## 決定事項

### 1. データモデルの拡張

#### SessionUserDataへのフィールド追加
`app/core/models/session.py`のSessionUserDataクラスに以下のフィールドを追加する：

```python
@dataclass
class SessionUserData:
    # 既存のフィールド...
    
    # 注文者名前（新規追加） - カタカナで保存
    customer_name: str | None = None
    customer_name_confirmed: bool = False
```

`customer_name_confirmed`フラグを追加する理由：
- 名前の確認状態を明確に管理
- 名前の訂正フローを正確に制御
- 最終確認前のバリデーションを簡潔に実装

#### CallSessionモデルへのフィールド追加
`app/core/models/call_session.py`のCallSessionクラスに以下を追加：

```python
@dataclass
class CallSession:
    # 既存のフィールド...
    customer_name: str | None = None  # 注文者名前（カタカナ）

    def to_dynamodb_item(self) -> dict[str, Any]:
        item = {
            # 既存のフィールド...
        }
        if self.customer_name:
            item["customer_name"] = self.customer_name
        return item

    @classmethod
    def from_dynamodb_item(cls, item: dict[str, Any]) -> "CallSession":
        return cls(
            # 既存のフィールド...
            customer_name=item.get("customer_name"),
        )
```

### 2. 会話フローの変更

現在の会話フローに名前確認ステップを追加する。プロンプトの会話フローセクションを以下のように修正：

```
### 6. 最後に注文商品の確認と復唱
- 発話内容: 「注文内容を確認させていただきます。[受取り日時] [注文商品と個数] [合計金額]円。以上でよろしいでしょうか？」
- ユーザーが肯定した場合次へ
- ユーザーが否定した場合：引き続き注文を聞く

### 7. 注文者名前の確認（新規追加）
- 発話内容：「恐れ入りますが、受け取りの際に使うお名前をお聞かせください」
- ユーザーが名前を伝える
- confirm_customer_name で名前を解釈（必ずカタカナで引数を渡す）
  - 例: ユーザー「やまだたろうです」→ interpreted_name_kana: "ヤマダタロウ"

### 8. 名前の復唱と確認（新規追加）
- 発話内容：「[お客様の名前のカタカナ]様でよろしいですか？」
- ユーザーが肯定したら save_customer_name で保存して次へ
- ユーザーが否定したら再度名前を確認

### 9. 最終確認の発話（既存の8を9に変更）
- 「最終確認をしております。しばらくお待ち下さい」と発話して次へ

### 10. confirm_order で注文を確定する（既存の9を10に変更）

### 11. end_call を呼び出して会話を終了する（既存の10を11に変更）
```

### 3. function_toolの実装

PhoneOrderAgentクラスに以下の2つのfunction_toolを追加：

#### confirm_customer_name
```python
@function_tool(
    name="confirm_customer_name",
    description="ユーザーが伝えた名前を解釈して確認用に整形する"
)
async def confirm_customer_name(
    self,
    customer_utterance: str,
    interpreted_name_kana: str,
) -> dict:
    """注文者の名前を解釈
    
    Args:
        customer_utterance: ユーザーの発話内容（例：「やまだたろうです」）
        interpreted_name_kana: 解釈した名前のカタカナ表記（例：「ヤマダタロウ」）
    
    Returns:
        解釈結果の辞書
    """
    self.logger.info("confirm_customer_name called")
    
    # 名前の基本的なバリデーション
    if not interpreted_name_kana or len(interpreted_name_kana.strip()) == 0:
        return {
            "success": False,
            "message": "お名前を聞き取ることができませんでした。もう一度お願いできますでしょうか。",
        }
    
    # 一時的に保存（確認待ち状態）
    self.userdata.customer_name = interpreted_name_kana.strip()
    
    return {
        "success": True,
        "name": interpreted_name_kana.strip(),
        "message": f"{interpreted_name_kana}様でよろしいですか？",
    }
```

#### save_customer_name
```python
@function_tool(
    name="save_customer_name",
    description="確認済みの注文者名前を保存する"
)
async def save_customer_name(self) -> dict:
    """注文者名前を確定保存
    
    Returns:
        保存結果
    """
    self.logger.info("save_customer_name called")
    
    if not self.userdata.customer_name:
        return {
            "success": False,
            "message": "名前が設定されていません。",
        }
    
    # 確認済みフラグを設定
    self.userdata.customer_name_confirmed = True
    
    self.logger.info("Customer name confirmed")
    
    return {
        "success": True,
        "message": f"{self.userdata.customer_name}様で承りました。",
    }
```

### 4. 注文確定時のバリデーション強化

confirm_order関数を修正して、名前の確認も必須とする：

```python
@function_tool(
    name="confirm_order",
    description="注文内容を確定し、最終処理を行う"
)
async def confirm_order(self) -> dict:
    """注文を確定する
    
    Returns:
        確定結果
    """
    self.logger.info("confirm_order called")
    
    # 受取日時の確認
    if not self.userdata.order_datetime:
        return {
            "success": False,
            "message": "受取日時が設定されていません。",
        }
    
    # 注文商品の確認
    if not self.userdata.order_items:
        return {
            "success": False,
            "message": "注文商品が設定されていません。",
        }
    
    # 注文者名前の確認（新規追加）
    if not self.userdata.customer_name_confirmed:
        return {
            "success": False,
            "message": "お客様のお名前が確認されていません。",
        }
    
    # ここで実際のシステムでは注文をバックエンドに送信する処理を行う
    
    # 注文確定フラグを設定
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

### 5. セッション終了時のデータ保存

SessionManagerのterminate処理で、customer_nameをCallSessionに含めて保存するよう修正が必要。CallSessionRepositoryでの保存時に、SessionUserDataからcustomer_nameを取得してCallSessionモデルに設定する。

### 6. エラーハンドリング

名前確認に関するリトライ管理を追加：

```python
# リトライキーに "customer_name" を追加
retry_key は以下を使用：
- "pickup_time": 受取時間の段階での聞き取り失敗
- "order_items": 商品注文の段階での聞き取り失敗  
- "customer_name": 名前確認の段階での聞き取り失敗（新規追加）
- "general": その他の一般的な聞き取り失敗
```

### 7. Slack通知の更新（暫定機能）

既存のSlack通知機能がある場合、customer_nameも含めて通知するよう更新：

```python
# SlackNotificationServiceの通知メッセージに追加
notification_text = f"""
セッションID: {session_id}
店舗名: {store_name}
発信番号: {phone_number}
お客様名: {customer_name}  # 新規追加
受取時間: {pickup_time}
注文内容: {order_details}
合計金額: {total_amount}円
"""
```

### 8. ログ出力に関する注意事項

**個人情報保護の観点から、customer_name（氏名）は一切ログに出力しない：**

- `self.logger.info()` で氏名を含めない
- デバッグ時も氏名の代わりに「<customer_name>」などのプレースホルダーを使用
- エラーメッセージにも氏名を含めない
- ログには処理の成功/失敗のみを記録

## 代替案の検討

### 代替案1: 会話の最初に名前を聞く
- 利点：早い段階で顧客を識別できる
- 欠点：注文をキャンセルした場合に不要な情報を取得してしまう
- 却下理由：注文が確定する見込みが高い段階で聞く方が適切

### 代替案2: 名前を必須としない（オプショナル）
- 利点：急いでいる顧客への対応が早い
- 欠点：受取時の混乱が解消されない
- 却下理由：要件として名前取得が必須とされている

### 代替案3: 専用のNameCollectionAgentを作成
- 利点：責務が明確に分離される
- 欠点：エージェント間のハンドオフが増え、会話が不自然になる
- 却下理由：名前確認は注文フローの一部として自然に行うべき

## 影響範囲

### 影響を受けるファイル
1. `app/core/models/session.py` - SessionUserDataクラス
2. `app/core/models/call_session.py` - CallSessionクラス
3. `app/agents/phone_order_agent.py` - PhoneOrderAgentクラス
4. `app/prompts/templates/phone_order.yaml` - プロンプトテンプレート（存在する場合）
5. `app/core/services/slack_notification_service.py` - Slack通知（存在する場合）
6. `tests/app/agents/test_phone_order_agent.py` - ユニットテスト
7. `docs/test/e2e/restaurant_phone_agent_order.md` - E2Eテストシナリオ

### データベーススキーマの変更
- DynamoDBのai_call_sessionsテーブルに`customer_name`属性が追加される
- 既存のレコードには影響なし（新規属性はオプショナル）

## リスクと対策

### リスク1: 名前の聞き取り精度
- リスク：音声認識で名前を正確に聞き取れない可能性
- 対策：復唱と確認のステップで誤認識を防ぐ

### リスク2: 会話時間の延長
- リスク：名前確認により通話時間が長くなる
- 対策：簡潔な確認フローと、スムーズな訂正プロセス

### リスク3: 個人情報の取り扱い
- リスク：名前という個人情報を新たに取得・保存する
- 対策：既存の電話番号と同様のセキュリティレベルで管理

## 設計の根拠

### カタカナ使用の理由
1. **音声認識の精度向上**
   - 音声認識エンジンは漢字変換で誤変換する可能性がある
   - カタカナ表記により、発音を正確に記録できる

2. **復唱時の正確性**
   - TTSエンジンがカタカナを読み上げる際、発音の曖昧さが減る
   - 「大和（やまと/だいわ）」のような読み方の混乱を避けられる

3. **シンプルな実装**
   - 漢字の当て字確認が不要になり、会話フローが簡潔になる
   - 名前の確認に要する時間を短縮できる

## 今後の拡張可能性

1. **名前の漢字表記サポート**
   - 将来的に漢字での表記も確認する機能を追加可能
   - カタカナ名前を基に、漢字候補を提示する機能

2. **リピーター認識**
   - 電話番号と名前（カタカナ）の組み合わせでリピーター顧客を認識
   - 2回目以降は「ヤマダ様、いつもありがとうございます」

3. **複数注文者の対応**
   - 代理注文の場合に、注文者と受取者を区別する機能

## 参考資料
- 既存の会話フロー: `docs/knowledge/restaurant_phone_agent.md`
- セッションデータモデル: `app/core/models/session.py`
- DynamoDBスキーマ: `terraform/staging/aws/dynamodb.tf`（該当する場合）