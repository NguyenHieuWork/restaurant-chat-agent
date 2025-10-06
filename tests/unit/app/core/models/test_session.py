"""SessionUserDataモデルのテスト"""

from app.core.models.session import SessionUserData


class TestSessionUserData:
    """SessionUserDataのテスト"""

    def test_customer_name_field_exists(self):
        """customer_nameフィールドが存在し、初期値がNoneであることを確認"""
        userdata = SessionUserData(session_id="test-session-001")
        assert hasattr(userdata, "customer_name")
        assert userdata.customer_name is None

    def test_customer_name_confirmed_field_exists(self):
        """customer_name_confirmedフィールドが存在し、初期値がFalseであることを確認"""
        userdata = SessionUserData(session_id="test-session-001")
        assert hasattr(userdata, "customer_name_confirmed")
        assert userdata.customer_name_confirmed is False

    def test_set_customer_name(self):
        """customer_nameに値を設定できることを確認"""
        userdata = SessionUserData(session_id="test-session-001")
        userdata.customer_name = "ヤマダタロウ"
        assert userdata.customer_name == "ヤマダタロウ"

    def test_set_customer_name_confirmed(self):
        """customer_name_confirmedに値を設定できることを確認"""
        userdata = SessionUserData(session_id="test-session-001")
        userdata.customer_name_confirmed = True
        assert userdata.customer_name_confirmed is True

    def test_customer_name_with_katakana(self):
        """カタカナの名前を正しく保存できることを確認"""
        userdata = SessionUserData(session_id="test-session-001")
        userdata.customer_name = "スズキハナコ"
        assert userdata.customer_name == "スズキハナコ"

    def test_customer_name_with_spaces(self):
        """スペースを含む名前（例：「ヤマダ タロウ」）を正しく保存できることを確認"""
        userdata = SessionUserData(session_id="test-session-001")
        userdata.customer_name = "ヤマダ タロウ"
        assert userdata.customer_name == "ヤマダ タロウ"

    def test_customer_name_persistence(self):
        """設定したcustomer_nameが他の属性の更新後も保持されることを確認"""
        userdata = SessionUserData(session_id="test-session-001")
        userdata.customer_name = "タナカ"
        userdata.total_amount = 1000
        userdata.order_confirmed = True
        assert userdata.customer_name == "タナカ"
