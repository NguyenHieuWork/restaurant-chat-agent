"""受取日時の検証サービス"""

from datetime import datetime, timedelta

from app.core.models.pickup_time import PickupTimeInterpretation
from app.core.models.store import Menu, StoreInfo, TemporaryHours
from app.core.models.validation import PickupTimeErrorKind, ValidationResult
from app.core.services.business_hours_calculator import BusinessHoursCalculator


class PickupTimeValidator:
    """受取日時の検証を行うクラス"""

    def __init__(
        self,
        store_info: StoreInfo,
        menus: list[Menu] | None = None,
        temporary_hours: list[TemporaryHours] | None = None,
    ):
        self.store_info = store_info
        self.menus = menus or []
        self.temporary_hours = temporary_hours or []
        self.business_hours_calculator = BusinessHoursCalculator()

    def _format_time_with_ampm(self, target_datetime: datetime) -> str:
        """時刻を午前/午後付きの形式で表示用にフォーマット"""
        hour = target_datetime.hour
        minute = target_datetime.minute

        if hour < 12:
            am_pm = "午前"
            display_hour = hour if hour != 0 else 12
        else:
            am_pm = "午後"
            display_hour = hour if hour <= 12 else hour - 12

        return f"{am_pm}{display_hour}時{minute:02d}分"

    def validate_from_interpretation(self, interpretation: PickupTimeInterpretation) -> ValidationResult:
        """LLMが解釈した受取時間情報を検証

        Args:
            interpretation: LLMが解釈した受取時間情報

        Returns:
            ValidationResult: 検証結果
        """
        # 曖昧な時間で確認が必要な場合
        if interpretation.needs_clarification:
            return ValidationResult(
                valid=False,
                message=interpretation.clarification_message or "申し訳ございません。具体的な時刻をお伝えください。",
                error_kind=PickupTimeErrorKind.ERR_INVALID_DATETIME,
            )

        # 最短時間の提案要求の場合
        if interpretation.interpretation_type == "suggestion_request":
            return self._handle_suggestion_request()

        # 通常の日時検証
        try:
            target_datetime = self._parse_datetime_from_interpretation(interpretation)
            return self._validate_datetime(target_datetime)
        except Exception:
            return ValidationResult(
                valid=False,
                message="申し訳ございません。日時を聞き取ることができませんでした。",
                error_kind=PickupTimeErrorKind.ERR_INVALID_DATETIME,
            )

    def _parse_datetime_from_interpretation(self, interpretation: PickupTimeInterpretation) -> datetime:
        """LLM解釈結果からdatetimeオブジェクトを生成"""
        return datetime.strptime(f"{interpretation.date} {interpretation.time}", "%Y-%m-%d %H:%M")

    def _handle_suggestion_request(self) -> ValidationResult:
        """最短時間の提案要求を処理"""
        now = datetime.now()
        min_time = now + timedelta(minutes=self.store_info.cooking_time_minutes + self.store_info.system_time_minutes)
        # 10分単位に切り上げ
        minutes = min_time.minute
        rounded_minutes = ((minutes + 9) // 10) * 10
        if rounded_minutes == 60:
            earliest_pickup = min_time.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        else:
            earliest_pickup = min_time.replace(minute=rounded_minutes, second=0, microsecond=0)

        # 営業時間を考慮した最短時間を計算
        target_date = earliest_pickup.date()
        daily_hours = self.business_hours_calculator.calculate_business_hours(
            self.menus, self.temporary_hours, target_date
        )

        if daily_hours is None:
            # 今日が休業日の場合、次の営業日を探す
            for i in range(1, self.store_info.takeout_end_days_offset + 1):
                next_date = now.date() + timedelta(days=i)
                next_hours = self.business_hours_calculator.calculate_business_hours(
                    self.menus, self.temporary_hours, next_date
                )
                if next_hours is not None:
                    # 次の営業日の開始時刻を最短時間とする
                    earliest_pickup = datetime.combine(
                        next_date, datetime.strptime(next_hours.periods[0].start_time, "%H:%M").time()
                    )
                    break
        else:
            # 営業時間内かチェック
            time_str = earliest_pickup.strftime("%H:%M")
            is_within_hours = False
            for period in daily_hours.periods:
                if period.start_time <= time_str <= period.end_time:
                    is_within_hours = True
                    break

            if not is_within_hours:
                # 営業時間外の場合、次の営業時間帯を探す
                for period in daily_hours.periods:
                    if time_str < period.start_time:
                        # この営業時間帯の開始時刻を使用
                        earliest_pickup = datetime.combine(
                            target_date, datetime.strptime(period.start_time, "%H:%M").time()
                        )
                        break
                else:
                    # 今日の営業時間は全て過ぎている、次の営業日を探す
                    for i in range(1, self.store_info.takeout_end_days_offset + 1):
                        next_date = now.date() + timedelta(days=i)
                        next_hours = self.business_hours_calculator.calculate_business_hours(
                            self.menus, self.temporary_hours, next_date
                        )
                        if next_hours is not None:
                            earliest_pickup = datetime.combine(
                                next_date, datetime.strptime(next_hours.periods[0].start_time, "%H:%M").time()
                            )
                            break

        return self._validate_datetime(earliest_pickup)

    def _validate_datetime(self, target_datetime: datetime) -> ValidationResult:
        """日時の各種検証を実行"""
        now = datetime.now()

        # 1. 過去時間チェック
        if target_datetime <= now:
            return ValidationResult(
                valid=False,
                message="申し訳ございません。過去の時間は指定できません。",
                error_kind=PickupTimeErrorKind.ERR_TARGET_DATE_BEFORE_CURRENT_TIME,
            )

        # 2. 受取可能期間チェック
        max_date = now + timedelta(days=self.store_info.takeout_end_days_offset)
        if target_datetime.date() > max_date.date():
            return ValidationResult(
                valid=False,
                message=(
                    f"申し訳ございません。ご予約は{self.store_info.takeout_end_days_offset}日先までとなっております。"
                ),
                error_kind=PickupTimeErrorKind.ERR_TAKEOUT_PERIOD_NOT_AVAILABLE,
            )

        # 3. 営業時間チェック
        business_validation = self._validate_business_hours(target_datetime)
        if not business_validation.valid:
            return business_validation

        # 4. 調理時間チェック
        cooking_validation = self._validate_cooking_time(target_datetime, now)
        if not cooking_validation.valid:
            return cooking_validation

        display_time = self._format_time_with_ampm(target_datetime)

        return ValidationResult(
            valid=True,
            data={
                "datetime": target_datetime.isoformat(),
                "display_date": target_datetime.strftime("%m月%d日"),
                "display_time": display_time,
            },
        )

    def _validate_business_hours(self, target_datetime: datetime) -> ValidationResult:
        """営業時間の検証"""
        target_date = target_datetime.date()
        target_time = target_datetime.strftime("%H:%M")

        # BusinessHoursCalculatorを使用
        daily_hours = self.business_hours_calculator.calculate_business_hours(
            self.menus, self.temporary_hours, target_date
        )

        # 臨時休業日の場合
        if daily_hours is None:
            # 臨時休業かメニューがないかを判定
            for temp_hours in self.temporary_hours:
                if self.business_hours_calculator._is_same_date(temp_hours, target_date) and temp_hours.is_closed:
                    return ValidationResult(
                        valid=False,
                        message=f"申し訳ございません。{target_date.strftime('%m月%d日')}は臨時休業日となっております。",
                        error_kind=PickupTimeErrorKind.ERR_TEMPORARY_CLOSED,
                    )

            return ValidationResult(
                valid=False,
                message="申し訳ございません。営業時間が設定されていません。",
                error_kind=PickupTimeErrorKind.ERR_NO_BUSINESS_HOURS,
            )

        # 営業時間内かチェック
        is_open = False
        for period in daily_hours.periods:
            if period.start_time <= target_time <= period.end_time:
                is_open = True
                break

        if not is_open:
            hours_str = ", ".join([f"{period.start_time}-{period.end_time}" for period in daily_hours.periods])

            # 臨時営業時間が設定されているかチェック
            has_temporary_hours = False
            for temp_hours in self.temporary_hours:
                if self.business_hours_calculator._is_same_date(temp_hours, target_date) and not temp_hours.is_closed:
                    has_temporary_hours = True
                    break

            if has_temporary_hours:
                # 臨時営業時間の場合
                return ValidationResult(
                    valid=False,
                    message=(
                        f"申し訳ございません。{target_date.strftime('%m月%d日')}は臨時営業日で、"
                        f"{hours_str}の営業となっております。"
                    ),
                    error_kind=PickupTimeErrorKind.ERR_STORE_MENU_NOT_AVAILABLE,
                )
            else:
                # 通常営業時間の場合
                weekday_name = ["月", "火", "水", "木", "金", "土", "日"][daily_hours.day_of_week.value]
                return ValidationResult(
                    valid=False,
                    message=(f"申し訳ございません。{weekday_name}曜日の営業時間は{hours_str}となっております。"),
                    error_kind=PickupTimeErrorKind.ERR_STORE_MENU_NOT_AVAILABLE,
                )

        return ValidationResult(valid=True)

    def _validate_cooking_time(self, target_datetime: datetime, now: datetime) -> ValidationResult:
        """調理時間の検証"""
        min_pickup_time = now + timedelta(
            minutes=self.store_info.cooking_time_minutes + self.store_info.system_time_minutes
        )

        if target_datetime < min_pickup_time:
            min_time_str = min_pickup_time.strftime("%H:%M")
            return ValidationResult(
                valid=False,
                message=(
                    f"申し訳ございません。調理にお時間をいただくため、最短で{min_time_str}以降のお受け取りとなります。"
                ),
                error_kind=PickupTimeErrorKind.ERR_COOKING_TIME_NOT_AVAILABLE,
            )

        return ValidationResult(valid=True)
