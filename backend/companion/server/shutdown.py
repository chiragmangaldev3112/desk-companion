"""'kill yourself': unload the models and quit Ollama."""

import contextlib
import os
import re
import time

import psutil

from companion.actions import mac
from companion.ai import ollama


def stop_ollama_processes() -> None:
    """Ask every Ollama process to end, on any OS."""
    for process in psutil.process_iter(["name"]):
        if re.sub(r"\.exe$", "", (process.info["name"] or "").lower()) in ("ollama", "ollama app"):
            with contextlib.suppress(psutil.Error):
                process.terminate()


def kill_everything() -> list[str]:
    """Unload every Ollama model and quit Ollama. (Electron and this server are stopped by the caller.)
    OLLAMA_KILL_DRYRUN=1 only reports what it would do."""
    dry = bool(os.environ.get("OLLAMA_KILL_DRYRUN"))
    done = []
    for model in ollama.loaded_models():
        done.append(f"unload model {model}")
        if not dry:
            try:
                ollama.unload(model)
            except Exception as e:  # keep shutting down
                done.append(f"could not unload {model}: {type(e).__name__}")
    if mac.IS_MAC:
        done.append("quit Ollama app")
        if not dry:
            mac.osascript('tell application "Ollama" to quit', timeout=10)
            time.sleep(1.0)
    done.append("stop remaining ollama processes")
    if not dry:
        stop_ollama_processes()
    return done
