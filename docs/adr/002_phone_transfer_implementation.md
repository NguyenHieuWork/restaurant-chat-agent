# ADR-002: 電話転送機能の実装

## ステータス
承認済み

## コンテキスト
現在の飲食店電話注文受付AIエージェントは、テイクアウト注文専用となっており、ユーザーがテイクアウト注文以外の目的で電話した場合は、「テイクアウト専用」であることを告げて電話を切る仕様となっている。

しかし、ユーザーの利便性を向上させるため、テイクアウト注文以外の目的（予約、営業時間の確認、場所の確認など）の場合でも、店舗への直接電話転送オプションを提供することで、ユーザーの目的を達成できるようにしたい。

## 要件
1. テイクアウト注文が目的ではない場合、電話を転送するかユーザーに尋ねる
2. 電話の転送を承諾したら、電話をつなぐ旨伝え、電話転送する
3. 電話の転送を拒否したら、役に立てなかったことを謝罪し、電話を切る

## 決定事項

### 1. 会話フローの変更
`docs/knowledge/restaurant_phone_agent.md`で定義されている会話フローを以下のように変更：
- テイクアウト注文の確認で「否定」された場合、電話を切る前に転送オプションを提案
- 転送確認のための新しい会話ステップを追加

### 2. 実装アーキテクチャ
以下のコンポーネントを変更・追加する：

#### 2.1 新しい環境変数
```
STORE_PHONE_NUMBER: 転送先の店舗電話番号（例: +819027337928）
```

#### 2.2 会話フローの管理方法
現在の実装では、明示的な状態管理は行われておらず、会話の流れはLLMのプロンプトとツール関数の呼び出しによって制御されている。

電話転送機能の実装においても、既存のパターンに従い：
- LLMにユーザーの転送意思を判断させる（プロンプトで適切に指示）
- LLMのプロンプトで会話フローを制御する
- `SessionUserData`に転送関連の情報を保持する（必要に応じて）

#### 2.3 新しい関数ツール
`transfer_to_store`関数を追加：
- LiveKit APIを使用してSIP参加者を作成
- 店舗の電話に転送

#### 2.4 プロンプトの更新
LLMのシステムプロンプトを更新して、以下の処理を追加：
- テイクアウト注文が否定された場合、店舗への転送を提案する
- ユーザーの応答から転送の意思を判断する
- 転送を希望する場合は`transfer_to_store`関数を呼び出す

### 3. 技術的実装詳細

#### 3.1 LiveKit APIの初期化
`LiveKitRestaurantAgent`クラス内で、LiveKit APIクライアントを初期化：
```python
from livekit import api

class LiveKitRestaurantAgent:
    def __init__(self, ...):
        # 環境変数からLiveKit APIの認証情報を取得
        livekit_url = os.getenv("LIVEKIT_URL")
        livekit_api_key = os.getenv("LIVEKIT_API_KEY")
        livekit_api_secret = os.getenv("LIVEKIT_API_SECRET")
        
        if livekit_url and livekit_api_key and livekit_api_secret:
            self._lk_api = api.LiveKitAPI(
                url=livekit_url,
                api_key=livekit_api_key,
                api_secret=livekit_api_secret
            )
        else:
            self._lk_api = None
            logger.warning("LiveKit API credentials not found. Phone transfer will be disabled.")
```

#### 3.2 電話転送の実装
```python
@function_tool
async def transfer_to_store(self) -> str:
    """店舗への電話転送を実行"""
    if not self._lk_api:
        return "FAILED: 電話転送機能が設定されていません"
    
    if not self._job_context:
        logger.error("JobContextが設定されていません")
        return "FAILED: セッション情報が利用できません"
    
    store_phone_number = os.getenv("STORE_PHONE_NUMBER")
    
    if not store_phone_number:
        logger.error("転送先電話番号が設定されていません")
        return "FAILED: 転送先電話番号が不足しています"
    
    try:
        # JobContextからルーム情報を取得
        room = self._job_context.room
        room_name = room.name
        
        # SIP参加者を探す
        sip_participants = [
            p for p in room.remote_participants.values()
            if p.kind == ParticipantKind.PARTICIPANT_KIND_SIP
        ]
        
        if not sip_participants:
            logger.error("SIP参加者が見つかりません")
            return "FAILED: 転送する通話参加者が見つかりません"
        
        # 最初のSIP参加者を使用
        sip_participant = sip_participants[0]
        participant_identity = sip_participant.identity
        
        # SIP参加者を転送（コールド転送）
        await self._lk_api.sip.transfer_sip_participant(
            api.TransferSIPParticipantRequest(
                room_name=room_name,
                participant_identity=participant_identity,
                transfer_to=f"tel:{store_phone_number}",
                play_dialtone=True
            )
        )
        
        logger.info(f"電話転送成功: {store_phone_number}へ転送しました")
        return "SUCCESS"
    except Exception as e:
        logger.error(f"電話転送エラー: {e}")
        return f"FAILED: {str(e)}"
```

**注意事項:**
- `CreateSIPParticipantRequest`から`TransferSIPParticipantRequest`に変更
- コールド転送により、元の通話セッションは終了します
- `transfer_to`パラメータは`tel:`プレフィックスを含む形式で指定
- `play_dialtone=True`で転送中にダイヤルトーンを再生

#### 3.3 会話フローの実装
1. テイクアウト注文確認で`analyze_response`が`NG`を返した場合
2. LLMプロンプトで転送を提案するメッセージを生成
3. LLMがユーザーの応答から転送の意思を判断
4. 転送を希望する場合：`transfer_to_store`を実行して転送
5. 転送を拒否する場合：謝罪メッセージを生成して電話を切る

### 4. エラーハンドリング
- SIPトランクIDや電話番号が設定されていない場合のエラー処理
- 転送に失敗した場合の代替処理（謝罪して電話を切る）
- タイムアウト処理（転送試行は最大10秒）

### 5. セキュリティ考慮事項
- 転送先電話番号は環境変数で管理（ハードコーディングしない）
- 転送ログの記録（監査用）
- 転送回数の制限（悪用防止）

## 利点
1. ユーザー体験の向上：テイクアウト以外の要望にも対応可能
2. 既存実装への影響が最小限：新しいステートと関数を追加するだけ
3. 設定の柔軟性：環境変数で転送先を管理

## 欠点
1. SIPトランクの設定が必要（追加コスト）
2. 転送時の通話品質がSIPプロバイダーに依存
3. 転送中のエラー処理が複雑

## 代替案検討
1. **転送せずに店舗の電話番号を案内**
   - 利点：実装が簡単、コストがかからない
   - 欠点：ユーザーが再度電話をかける手間

2. **メッセージング機能で店舗に通知**
   - 利点：非同期処理が可能
   - 欠点：リアルタイム性が失われる

## 参考資料
- [LiveKit Python SIP Example](https://github.com/livekit-examples/python-agents-examples/blob/f7e1c1d787ef644b78053a7a4ba98493fc413ebe/telephony/make_call/make_call.py)
- [LiveKit SIP Documentation](https://docs.livekit.io/guides/sip/)
- GitHub Issue #64: https://github.com/tacoms-inc-dev/organization-camel/issues/64
