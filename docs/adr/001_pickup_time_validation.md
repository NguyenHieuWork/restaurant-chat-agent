# 001: 受取時間バリデーション機能の設計

## ステータス
承認済み

## コンテキスト
現在の`PickupTimeValidator`の実装には以下の課題があります：

1. 臨時営業時間（休業日、時間変更）が考慮されていない
2. メニューごとの提供時間帯が考慮されていない  
3. メニューの提供時間から店舗の営業時間を導出する機能がない
4. 臨時営業時間による営業時間の上書き処理がない
5. 最短提供時間の計算で臨時営業時間が考慮されていない

これらの問題を解決し、業務知識ドキュメントに定義されたロジックを正確に実装する必要があります。

## 決定事項

### 1. LLMへの指示とプロンプトエンジニアリング

#### 1.1 システムプロンプトへの追加情報

LLMが受取日時を正しく解釈できるよう、必要最小限の情報をシステムプロンプトに追加します：

```yaml
pickup_time_context:
  current_datetime: "2024-07-01 14:30"  # 現在日時
  # 営業時間は7日分のみ提供（受取可能期間または7日のいずれか短い方）
  store_hours:  # 店舗営業時間（臨時営業時間適用済み）
    - date: "2024-07-01"
      day_of_week: "月"
      hours: "11:00-21:00"
      is_closed: false
    - date: "2024-07-02"
      day_of_week: "火"
      hours: "11:00-21:00"
      is_closed: false
    # ... 最大7日分
  regular_hours:  # 通常営業時間（8日目以降の参考用）
    monday: "11:00-21:00"
    tuesday: "11:00-21:00"
    wednesday: "11:00-21:00"
    thursday: "11:00-21:00"
    friday: "11:00-22:00"
    saturday: "10:00-22:00"
    sunday: "10:00-21:00"
  cooking_time: 15  # 調理時間（分）
  earliest_pickup: "2024-07-01 15:00"  # 最短受取可能時間
  pickup_available_period:
    start: "2024-07-01"  # 受取可能開始日
    end: "2024-07-08"    # 受取可能終了日
```

#### 1.3 コンテキスト長最適化戦略

1. **動的な日数調整**
   - デフォルトは7日分の営業時間情報を提供
   - 受取可能期間が7日未満の場合は、その期間分のみ提供
   - 例：受取可能期間が3日間なら3日分のみ

2. **8日目以降の対応**
   - 通常営業時間（regular_hours）を曜日ベースで提供
   - LLMには「7日目以降は通常営業時間を参照」と指示
   - 臨時営業時間の確認が必要な場合は、別途APIで確認

3. **情報の圧縮**
   - 連続する同じ営業時間はグループ化しない（実装の複雑性を避ける）
   - 必要な情報のみを含める（不要なメタデータは除外）

#### 1.2 日時解釈のためのLLM指示

```yaml
pickup_time_interpretation_rules:
  relative_time:
    - "30分後、1時間後など → 現在時刻に加算"
    - "明日、来週など → 現在日付を基準に計算"
  absolute_time:
    - "7月1日15時など → そのまま解釈"
    - "年をまたぐ場合（12月31日に1月1日を指定）→ 翌年として解釈"
  ambiguous_time:
    - "15時（日付なし）→ 今日の15時。ただし過去なら明日"
    - "1日15時（月なし）→ 当月または翌月"
    - "昼、夜など → 具体的な時刻を確認"
  request_suggestion:
    - "最短で → earliest_pickupを提案"
    - "すぐに → earliest_pickupを提案"
```

### 2. LLMの日時解釈と検証

LLMが日時解釈を行い、コード側では検証のみを行います：

```python
# LLMが解釈して返すデータ構造
pickup_time_interpretation = {
    "date": "2024-07-01",  # YYYY-MM-DD形式
    "time": "15:00",       # HH:MM形式
    "needs_clarification": False,
    "interpretation_type": "absolute" | "suggestion_request"
}
```

既存の`PickupTimeValidator`がこのデータを受け取って検証します。DateTimeParserの拡張は不要です。

### 3. 営業時間の計算ロジックの実装

新しいクラス`BusinessHoursCalculator`を作成し、以下の責務を持たせます：

```python
class BusinessHoursCalculator:
    """店舗の営業時間を計算するクラス"""
    
    def calculate_business_hours(
        self,
        menus: list[Menu],
        temporary_hours: list[TemporaryHours],
        target_date: date
    ) -> BusinessHours | None:
        """
        指定日の営業時間を計算
        1. メニューの提供時間から基本営業時間を導出
        2. 臨時営業時間で上書き
        3. 休業日の場合はNoneを返す
        """
```

### 4. PickupTimeValidatorの改修

既存の`PickupTimeValidator`を以下のように改修します：

```python
class PickupTimeValidator:
    def __init__(
        self,
        store_info: StoreInfo,
        menus: list[Menu],
        temporary_hours: list[TemporaryHours]
    ):
        self.store_info = store_info
        self.menus = menus
        self.temporary_hours = temporary_hours
        self.business_hours_calculator = BusinessHoursCalculator()
```

主な変更点：
- コンストラクタでメニューと臨時営業時間を受け取る
- `BusinessHoursCalculator`を使用して動的に営業時間を計算
- バリデーションロジックを業務知識に基づいて修正

### 5. バリデーションロジックの詳細

#### 5.1 営業時間の導出
1. メニューの`day_of_week_periods`から曜日ごとの提供時間を取得
2. 同じ曜日の全メニューの提供時間を統合（最早開始時間〜最遅終了時間）
3. 臨時営業時間が設定されている場合は上書き
4. 休業日（`is_closed=True`）の場合は営業なし

#### 5.2 受取日時のバリデーション
以下の条件を全て満たす場合のみ有効：
1. 指定受取日時が「現在日時 + 調理時間」より後
2. 指定受取日が休業日でない
3. 指定受取日時が営業時間内（臨時営業時間考慮）
4. 指定受取日時がメニュー提供時間内
5. 指定受取日が受取可能期間内

#### 5.3 最短提供時間の計算
1. 基準時間 = 10分単位切り上げ(現在時刻 + 調理時間 + 10分)
2. 営業開始時間と基準時間の遅い方を採用
3. 臨時営業時間を考慮

### 6. エラーハンドリング

`PickupTimeErrorKind`に以下を追加：
- `TEMPORARY_CLOSED`: 臨時休業日
- `OUT_OF_MENU_HOURS`: メニュー提供時間外
- `NO_BUSINESS_HOURS`: 営業時間が設定されていない

### 7. テスト戦略

以下のケースを網羅的にテスト：
1. 通常営業時間のみの場合
2. 臨時営業時間で上書きされる場合
3. 臨時休業日の場合
4. 複数メニューの提供時間が重なる/重ならない場合
5. 最短提供時間の計算（営業前/営業中）
6. 境界値テスト（営業開始/終了時刻ぴったり）

## 影響範囲

- `PickupTimeValidator`クラスの修正
- 新規クラス`BusinessHoursCalculator`の追加
- `PickupTimeErrorKind`列挙型への値追加
- LLM用プロンプト生成機能の追加（新規クラス`PickupTimeContextBuilder`）
- 既存のテストケースの修正と新規テストの追加

## 代替案

1. **営業時間を事前計算してキャッシュ**
   - メリット：パフォーマンス向上
   - デメリット：データ更新時の整合性管理が複雑
   - 不採用理由：現時点では過剰な最適化

2. **既存のPickupTimeValidatorに全ロジックを実装**
   - メリット：クラス数が増えない
   - デメリット：単一責任の原則違反、テストが困難
   - 不採用理由：責務が多すぎて保守性が低下

## 実装順序

1. `BusinessHoursCalculator`クラスの実装とテスト
2. `PickupTimeErrorKind`への値追加
3. `PickupTimeValidator`の改修
4. LLM用プロンプト生成機能の実装
5. 統合テストの実装
6. 既存テストの修正
