"""One function per message the window can send."""

import asyncio
import base64
import time

from companion import config, profile
from companion import constants as C
from companion.constants import AgentState, ClientMsg, ServerMsg
from companion.security import privacy
from companion.server import state
from companion.server.routing import intents
from companion.server.session import Session
from companion.voice import match_wake


async def on_chat(s: Session, m: dict) -> None:
    if text := m.get("text", "").strip():
        s.voice_session = False
        s.start(text)


async def on_audio(s: Session, m: dict) -> None:
    """Push-to-talk clip."""
    await s.send(type=ServerMsg.STATE, state=AgentState.TRANSCRIBING)
    pcm = base64.b64decode(m["data"])
    text = await asyncio.get_running_loop().run_in_executor(None, state.stt.transcribe, pcm)
    await s.send(type=ServerMsg.TRANSCRIPT, text=text)
    if text:
        s.voice_session = True
        s.start(text)
    else:
        await s.send(type=ServerMsg.STATE, state=AgentState.IDLE)


async def _transcribe_wake_clip(pcm: bytes, in_window: bool) -> str | None:
    """Text of an always-on clip, or None if it was not addressed to us. What was said is never logged."""
    loop = asyncio.get_running_loop()
    started = time.time()
    duration = len(pcm) / C.PCM_BYTES_PER_SECOND
    if in_window:  # conversation active: go straight to the accurate model
        text = (await loop.run_in_executor(None, lambda: state.stt.transcribe(pcm))).strip()
    else:  # cheap gate first; only wake-word clips reach the big model
        rough = (await loop.run_in_executor(None, lambda: state.gate.transcribe(pcm, lang="en"))).strip()
        if not match_wake(rough, config.PERSONAS.keys())[0]:
            print(f"[wake] {duration:.1f}s clip ignored (not addressed to me, {time.time() - started:.1f}s)", flush=True)
            return None
        full = (await loop.run_in_executor(None, lambda: state.stt.transcribe(pcm))).strip()
        text = full if match_wake(full, config.PERSONAS.keys())[0] else rough
    print(f"[wake] {duration:.1f}s clip transcribed ({time.time() - started:.1f}s)", flush=True)
    return text


async def _sleep(s: Session) -> None:
    s.voice_session, s.awake_until = False, 0.0
    await s.send(type=ServerMsg.SLEEP)


async def on_wake_audio(s: Session, m: dict) -> None:
    """Always-on clip: act on a wake word, or on a follow-up inside the conversation window."""
    pcm = base64.b64decode(m["data"])
    duration = len(pcm) / C.PCM_BYTES_PER_SECOND
    in_window = s.voice_session and time.time() < s.awake_until
    if s.wake_busy or duration < C.MIN_CLIP_SECONDS or (duration > C.MAX_AMBIENT_CLIP_SECONDS and not in_window):
        return  # busy / blip / long ambient noise: drop without transcribing
    s.wake_busy = True
    try:
        text = await _transcribe_wake_clip(pcm, in_window)
    finally:
        s.wake_busy = False
    if text is None:
        return
    hit, rest, who = match_wake(text, config.PERSONAS.keys())
    if not hit and in_window and text:
        answering = bool(s.pending and (intents.YES.match(text) or intents.NO.match(text)))
        if intents.END.match(text):  # "that's all" -> back to wake-word-only
            await _sleep(s)
            return
        if not answering and (intents.NOISE.match(text) or len(text.split()) < 2):
            return  # noise or a stray word: keep the window open
        hit, rest = True, text
    if not hit:
        return  # not for us: discarded, nothing stored or sent
    if not rest and duration > C.MAX_BARE_WAKE_SECONDS and not in_window:
        return
    if rest and intents.END.match(rest):
        await _sleep(s)
        return
    await _wake(s, text, rest, who)


async def _wake(s: Session, heard: str, rest: str, who: str | None) -> None:
    s.cancel()  # barge-in
    s.voice_session = True
    if who and who != s.persona:  # addressed another persona by name -> switch to them
        s.persona = who
        s.history.clear()
        await s.send(type=ServerMsg.PERSONA, id=who)
    if rest:
        s.awake_until = 0.0  # re-opened by 'speech_end' once the reply has been spoken
        await s.send(type=ServerMsg.WAKE, heard=heard)
        await s.send(type=ServerMsg.TRANSCRIPT, text=rest)
        s.start(rest)
    else:
        s.awake_until = time.time() + config.CONVO_SECONDS
        await s.send(type=ServerMsg.WAKE, heard=heard, waiting=True)
        await s.send(type=ServerMsg.AWAKE, seconds=config.CONVO_SECONDS)


async def on_greet(s: Session, m: dict) -> None:
    """Laptop opened / user logged in."""
    prof = profile.load()
    if prof["greet"] and not s.pending_speech():
        text = profile.greeting(prof["name"])
        s.voice_session = True  # their reply needs no wake word
        print("[greet] greeting spoken", flush=True)
        await s.announce("[happy] " + text)


async def on_speech_end(s: Session, m: dict) -> None:
    """The window finished playing the reply."""
    if s.voice_session and not s.pending_speech():
        s.awake_until = time.time() + config.CONVO_SECONDS
        await s.send(type=ServerMsg.AWAKE, seconds=config.CONVO_SECONDS)


async def on_approve(s: Session, m: dict) -> None:
    ok, aid = bool(m.get("ok")), str(m.get("id"))
    if not s.resolve_ask(ok, m.get("value"), aid):
        asyncio.create_task(s.resolve(ok, aid))


async def on_privacy(s: Session, m: dict) -> None:
    await s.set_privacy(bool(m.get("on")))


async def on_screen_control(s: Session, m: dict) -> None:
    s.screen_ok = bool(m.get("on")) and not privacy.enabled()
    await s.send(type=ServerMsg.SCREEN_CONTROL, on=s.screen_ok)


async def on_interrupt(s: Session, m: dict) -> None:
    s.stop_flag = True
    s.cancel()
    await s.send(type=ServerMsg.STATE, state=AgentState.IDLE)


async def on_persona(s: Session, m: dict) -> None:
    if m.get("id") in config.PERSONAS:
        s.persona = m["id"]
        s.history.clear()
        await s.send(type=ServerMsg.PERSONA, id=s.persona)


async def on_watch(s: Session, m: dict) -> None:
    await s.set_watch(bool(m.get("on")))


async def on_look(s: Session, m: dict) -> None:
    s.start("Look at my screen and tell me what you see.")


async def on_pomodoro(s: Session, m: dict) -> None:
    result = state.pomo.start(m.get("minutes", 25)) if m.get("action") == "start" else state.pomo.stop()
    await s.send(type=ServerMsg.TOOL_RESULT, name=C.ToolName.POMODORO, result=result)


HANDLERS = {
    ClientMsg.CHAT: on_chat,
    ClientMsg.AUDIO: on_audio,
    ClientMsg.WAKE_AUDIO: on_wake_audio,
    ClientMsg.APPROVE: on_approve,
    ClientMsg.PRIVACY: on_privacy,
    ClientMsg.SCREEN_CONTROL: on_screen_control,
    ClientMsg.INTERRUPT: on_interrupt,
    ClientMsg.PERSONA: on_persona,
    ClientMsg.WATCH: on_watch,
    ClientMsg.LOOK: on_look,
    ClientMsg.POMODORO: on_pomodoro,
    ClientMsg.GREET: on_greet,
    ClientMsg.SPEECH_END: on_speech_end,
}
MICROPHONE = {ClientMsg.AUDIO, ClientMsg.WAKE_AUDIO}


async def dispatch(s: Session, m: dict) -> None:
    kind = m.get("type")
    if kind in MICROPHONE and privacy.enabled():
        return  # privacy mode: never transcribe
    if handler := HANDLERS.get(kind):
        await handler(s, m)
