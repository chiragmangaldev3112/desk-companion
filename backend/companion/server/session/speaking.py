"""Turning reply text into spoken sentences."""

import asyncio
import base64
import re

from companion import config
from companion.constants import ServerMsg
from companion.server import state
from companion.server.base import SessionBase
from companion.voice import clean_for_speech, extract_emotion


class SpeakingMixin(SessionBase):
    async def speak_loop(self, q: asyncio.Queue):
        emotion, idx, loop = "neutral", 0, asyncio.get_running_loop()
        voice = config.PERSONAS[self.persona]["voice"]
        while (item := await q.get()) is not None:
            text, emotion = extract_emotion(item, emotion)
            text = clean_for_speech(text)
            if not re.search(r"\w", text):
                text = ""
            if not text:
                if emotion:
                    await self.send(type=ServerMsg.EMOTION, name=emotion)
                continue
            if not state.tts.available:
                await self.send(type=ServerMsg.SENTENCE, idx=idx, text=text, emotion=emotion, audio=None, duration=0)
                idx += 1
                continue
            try:
                wav, dur = await loop.run_in_executor(None, state.tts.synth_wav, text, voice, self.lang)
            except Exception as e:
                await self.send(type=ServerMsg.ERROR, message=f"tts: {e}")
                continue
            await self.send(
                type=ServerMsg.SENTENCE, idx=idx, text=text, emotion=emotion, audio=base64.b64encode(wav).decode(), duration=round(dur, 2)
            )
            idx += 1

    async def announce(self, text: str):
        """Speak something unprompted (meeting alerts). Waits politely if a reply is in progress."""
        for _ in range(60):
            if not self.pending_speech():
                break
            await asyncio.sleep(0.5)

        async def go():
            q: asyncio.Queue = asyncio.Queue()
            speaker = asyncio.create_task(self.speak_loop(q))
            await self.send(type=ServerMsg.REPLY_START)
            await self.send(type=ServerMsg.TOKEN, text=text)
            await q.put(text)
            await q.put(None)
            await speaker
            await self.send(type=ServerMsg.DONE, seconds=0)

        self.task = asyncio.create_task(go())

    def pending_speech(self) -> bool:
        return bool(self.task and not self.task.done())
