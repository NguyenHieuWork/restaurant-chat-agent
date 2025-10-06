# ADR-004: セッション終了時の会話履歴保存処理

## 概要

電話が切断された際に会話履歴がDynamoDBに保存されない問題を修正する。

## 問題

現在の実装では、エージェントの`close`メソッドがログを出力するだけで、`SessionManager.terminate()`を呼び出していない。その結果、会話履歴がDynamoDBに保存されない。

## 決定

LiveKit Agentsの`CloseEvent`ハンドラで適切に終了処理を行う。

### 実装方針

1. **エージェントの`close`メソッドの修正**
   - `CloseEvent.reason`を確認して適切な`TerminationReason`を設定
   - `session_manager.terminate()`を呼び出して会話履歴を保存

2. **CloseReasonとTerminationReasonのマッピング**
   ```python
   # LiveKit CloseReason -> TerminationReason
   PARTICIPANT_DISCONNECTED -> USER_HANGUP
   ERROR -> AGENT_ERROR  
   JOB_SHUTDOWN -> AGENT_ERROR
   USER_INITIATED -> 既に設定されている理由を維持
   TASK_COMPLETED -> 既に設定されている理由を維持
   ```

3. **非同期処理の考慮**
   - `close`メソッドは同期メソッドのため、`asyncio.create_task()`を使用して非同期処理を実行

### 実装例

```python
def close(self, ev: CloseEvent):
    """セッション終了時の処理"""
    self.logger.info(f"Agent close called: reason={ev.reason}")
    
    # 既に終了理由が設定されていない場合のみ設定
    if not self.userdata.termination_reason:
        # CloseReasonに基づいて適切なTerminationReasonを設定
        reason_mapping = {
            "PARTICIPANT_DISCONNECTED": TerminationReason.USER_HANGUP,
            "ERROR": TerminationReason.AGENT_ERROR,
            "JOB_SHUTDOWN": TerminationReason.AGENT_ERROR,
        }
        
        close_reason_str = str(ev.reason).split('.')[-1]  # CloseReason.ERROR -> ERROR
        termination_reason = reason_mapping.get(close_reason_str)
        
        if termination_reason:
            self.userdata.set_termination_reason(termination_reason)
    
    # 会話履歴を保存
    asyncio.create_task(self.session_manager.terminate())
```

## 影響範囲

- `PhoneOrderAgent.close()`
- `RouterAgent.close()`
- `BaseRestaurantAgent`に共通実装を追加（オプション）

## 利点

1. **データの確実な保存**: 電話切断時に会話履歴が確実にDynamoDBに保存される
2. **終了理由の記録**: なぜセッションが終了したのか追跡可能
3. **障害分析の改善**: ユーザー切断とエラーによる切断を区別可能

## 欠点

- 非同期処理のため、極めて短時間でプロセスが終了した場合、保存が完了しない可能性がある
- ただし、LiveKit Agentsのシャットダウン処理により、通常は十分な時間が確保される

## 代替案

1. **BaseRestaurantAgentに共通実装**
   - 各エージェントで重複を避けるため、基底クラスに実装
   - ただし、エージェント固有の処理が必要な場合に制約となる

2. **同期的な保存処理**
   - `close`メソッドを非同期メソッドに変更
   - LiveKit Agentsの仕様変更が必要で現実的でない

## 参考資料

- LiveKit Agents CloseEvent: セッション終了時に発行されるイベント
- ADR-003: DynamoDBへの会話履歴保存設計