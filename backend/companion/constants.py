"""Shared limits, timings and the WebSocket message names (kept in step with app/src/shared/constants.js)."""

from enum import StrEnum

# conversation
MAX_TOOL_ROUNDS = 3
HISTORY_LIMIT = 14
APPROVAL_TTL_SECONDS = 300
TELEMETRY_INTERVAL_SECONDS = 1.0

# microphone clips: 16 kHz, mono, 16-bit
PCM_BYTES_PER_SECOND = 32_000
MIN_CLIP_SECONDS = 0.5
MAX_AMBIENT_CLIP_SECONDS = 7.0  # longer than this outside a conversation is background noise
MAX_BARE_WAKE_SECONDS = 3.5  # a long clip that is only a wake word is noise too

# screen watch (opt-in)
WATCH_INTERVAL_SECONDS = 15
WATCH_MAX_SECONDS = 15 * 60  # it switches itself off
WATCH_IMAGE_SIDE = 768

# meeting alerts
ALERT_POLL_SECONDS = 30
CALENDAR_REFRESH_SECONDS = 300


class ToolName(StrEnum):
    OPEN_APP = "open_app"
    OPEN_URL = "open_url"
    READ_CLIPBOARD = "read_clipboard"
    SYSTEM_STATS = "system_stats"
    LOOK_AT_SCREEN = "look_at_screen"
    WINDOW_CONTROL = "window_control"
    OPEN_PROJECT = "open_project"
    SCREEN_TASK = "screen_task"
    REMEMBER = "remember"
    RECALL = "recall"
    POMODORO = "pomodoro"
    ADD_REMINDER = "add_reminder"
    LIST_REMINDERS = "list_reminders"
    CALENDAR = "calendar"
    MEETING_ALERTS = "meeting_alerts"
    WEB_SEARCH = "web_search"
    DRAFT_MESSAGE = "draft_message"
    SEND_MESSAGE = "send_message"
    ASK_CLAUDE = "ask_claude"
    ANNOTATE_SCREEN = "annotate_screen"


class AgentState(StrEnum):
    """what the window is told the assistant is doing"""

    IDLE = "idle"
    TRANSCRIBING = "transcribing"
    THINKING = "thinking"
    LOOKING = "looking"


class ApprovalKind(StrEnum):
    SEND = "send"  # a chat message
    EDIT = "edit"  # Claude Code editing files
    ASK = "ask"  # a card with custom buttons


class ClientMsg(StrEnum):
    """window -> server"""

    CHAT = "chat"
    AUDIO = "audio"
    WAKE_AUDIO = "wake_audio"
    APPROVE = "approve"
    INTERRUPT = "interrupt"
    PERSONA = "persona"
    PRIVACY = "privacy"
    SCREEN_CONTROL = "screen_control"
    LOOK = "look"
    POMODORO = "pomodoro"
    GREET = "greet"
    SPEECH_END = "speech_end"
    WATCH = "watch"


class ServerMsg(StrEnum):
    """server -> window"""

    HELLO = "hello"
    PRIVACY = "privacy"
    TELEMETRY = "telemetry"
    STATE = "state"
    TOKEN = "token"
    REPLY_START = "reply_start"
    SENTENCE = "sentence"
    EMOTION = "emotion"
    DONE = "done"
    ERROR = "error"
    TOOL = "tool"
    TOOL_RESULT = "tool_result"
    APPROVAL = "approval"
    MARKER = "marker"
    TRANSCRIPT = "transcript"
    WAKE = "wake"
    AWAKE = "awake"
    SLEEP = "sleep"
    PERSONA = "persona"
    LANGUAGE = "language"
    SCREEN_CONTROL = "screen_control"
    WATCH = "watch"
    ANNOTATE = "annotate"
    QUIT = "quit"
