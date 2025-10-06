"""Phase 1: マルチエージェント基盤のエントリーポイント"""

import asyncio
import logging
import sys

from dotenv import load_dotenv
from google.genai import types  # ty: ignore[unresolved-import]
from livekit.agents import (
    AgentSession,
    AutoSubscribe,
    BackgroundAudioPlayer,
    JobContext,
    JobRequest,
    WorkerOptions,
    cli,
)
from livekit.plugins import deepgram, google, silero
from pydantic import ValidationError

from app.agents.router_agent import RouterAgent
from app.core.config import get_settings
from app.core.logging.setup import setup_logging
from app.core.models.common import SessionState
from app.session.session_manager import SessionManager

# 環境変数を読み込む
load_dotenv()


# 設定の検証と初期化
def validate_environment():
    """起動時の環境変数検証"""
    try:
        settings = get_settings()
        logger = logging.getLogger(__name__)
        logger.info(f"環境変数の読み込み完了: {settings.app_env}")
        return settings
    except ValidationError as e:
        # 基本的なログ設定
        logging.basicConfig(
            level=logging.ERROR,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        )
        logger = logging.getLogger(__name__)
        logger.error("必須環境変数が不足しています:")
        for error in e.errors():
            logger.error(f"  - {error['loc'][0]}: {error['msg']}")
        sys.exit(1)


# プロセス起動時に設定を読み込み
settings = validate_environment()

# ログ設定の初期化
setup_logging(settings)
logger = logging.getLogger(__name__)


async def entrypoint(ctx: JobContext):
    """エントリーポイント"""
    logger.info(f"New session started - Room: {ctx.room.name}")

    # セッションマネージャーの初期化
    session_manager = SessionManager(ctx, settings)
    userdata = await session_manager.initialize()

    # 初期エージェント（RouterAgent）でスタート
    initial_agent = RouterAgent(
        session_manager=session_manager,
        userdata=userdata,
        settings=settings,  # settingsを渡す
    )

    # STT、TTS、LLMの設定を作成
    stt = deepgram.STT(
        api_key=settings.deepgram_api_key,
        model=settings.deepgram_model,
        language="ja-JP",
        interim_results=True,
        smart_format=True,
        mip_opt_out=True,
    )

    tts = google.TTS(
        language="ja-JP",
        voice_name=settings.google_tts_voice_name,
        gender="female",
        speaking_rate=settings.livekit_tts_speed,
        use_streaming=False,
    )

    llm = google.LLM(
        model=settings.google_llm_model_phone_order_agent,
        temperature=0.3,
        vertexai=True,
        location="global",
        http_options=types.HttpOptions(
            timeout=5000  # 5秒（ミリ秒単位）
        ),
    )

    # AgentSessionの初期化
    session = AgentSession(
        vad=silero.VAD.load(min_speech_duration=0.1),
        stt=stt,
        tts=tts,
        llm=llm,
    )

    # ルームへの接続
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)

    # 会話の間を埋めるために、思考中の音を再生
    background_audio = BackgroundAudioPlayer(
        # 商用利用可能サウンド(説明ウインドウが開く)
        # https://soundeffect-lab.info/sound/button/
        thinking_sound="app/static/audio/thinking_sound.mp3",
    )
    await background_audio.start(room=ctx.room, agent_session=session)

    # セッションの開始
    await session.start(agent=initial_agent, room=ctx.room)

    logger.info("Session started with RouterAgent")

    # セッションの終了を待つ
    # エージェント切り替えは@function_toolが返すAgentインスタンスで自動的に処理される
    # EventCoordinatorが終了を処理するため、ここでは待機のみ
    try:
        while userdata.session_state == SessionState.ACTIVE:
            await asyncio.sleep(0.5)  # 0.5秒ごとにチェック
    except asyncio.CancelledError:
        logger.info("Session wait loop cancelled")

    # 5秒間待つ
    await asyncio.sleep(5)
    current_speech = session.current_speech
    if current_speech:
        await current_speech.wait_for_playout()

    # セッションマネージャーの終了処理
    await session_manager.terminate()
    await session.aclose()

    # delete_roomでSSLエラーが発生する場合があるため、エラーハンドリング
    try:
        await ctx.delete_room()
    except Exception as e:
        # WebSocket接続が既にクローズされている場合のエラーは無視
        if "SSL" in str(e) or "Connection lost" in str(e):
            logger.debug(f"Room deletion skipped due to connection closed: {e}")
        else:
            logger.error(f"Error deleting room: {e}", exc_info=True)

    logger.info("Session ended")


async def request_fnc(req: JobRequest):
    """ジョブリクエストの処理"""
    logger.info(f"Job request received - Room: {req.room.name}")
    # すべてのリクエストを受け入れる
    await req.accept()  # accept()はエントリーポイントを引数に取らない


if __name__ == "__main__":
    # LiveKit Agentsの起動
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            request_fnc=request_fnc,
            agent_name="restaurant-phone-agent",
        )
    )
