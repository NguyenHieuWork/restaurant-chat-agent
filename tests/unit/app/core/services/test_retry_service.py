"""RetryServiceのテスト"""

from app.core.services.retry_service import RetryService


class TestRetryService:
    """RetryServiceのテストクラス"""

    def test_default_max_retries(self):
        """デフォルトの最大リトライ回数のテスト"""
        service = RetryService()
        assert service.max_retries == 5

    def test_custom_max_retries(self):
        """カスタム最大リトライ回数のテスト"""
        service = RetryService(max_retries=3)
        assert service.max_retries == 3

    def test_should_terminate_false(self):
        """リトライ上限に達していない場合のテスト"""
        service = RetryService(max_retries=5)
        assert service.should_terminate(0) is False
        assert service.should_terminate(1) is False
        assert service.should_terminate(4) is False

    def test_should_terminate_true(self):
        """リトライ上限に達した場合のテスト"""
        service = RetryService(max_retries=5)
        assert service.should_terminate(5) is True
        assert service.should_terminate(6) is True

    def test_termination_message(self):
        """終了メッセージのテスト"""
        service = RetryService()
        message = service.get_termination_message()
        assert "申し訳ございません" in message
        assert "お聞き取りが困難" in message
        assert "ありがとうございました" in message

    def test_retry_message_default(self):
        """リトライメッセージのテスト"""
        service = RetryService()
        message = service.get_retry_message("test_key", 1)
        assert message == "もう一度お聞かせください。"
