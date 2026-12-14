"""Running AppleScript. Values are passed as arguments, never pasted into the script text."""

import asyncio
import platform
import subprocess

IS_MAC = platform.system() == "Darwin"


def osascript(script: str, *args: str, timeout: float = 30) -> subprocess.CompletedProcess:
    return subprocess.run(["osascript", "-e", script, *args], capture_output=True, text=True, timeout=timeout)


async def osascript_async(script: str, *args: str, timeout: float = 30) -> subprocess.CompletedProcess:
    return await asyncio.to_thread(osascript, script, *args, timeout=timeout)
