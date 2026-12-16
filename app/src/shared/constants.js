// Message names exchanged with the backend. Keep in step with backend/companion/constants.py (a test checks this).

/**
 * @typedef {{ type: string } & Record<string, unknown>} Message  One JSON frame on the WebSocket.
 * @typedef {{ label: string, value: string }} ApprovalButton
 * @typedef {{ type: 'approval', id: string, kind: 'send'|'edit'|'ask'|'screen', title: string, body: string,
 *             buttons?: ApprovalButton[], yes?: string }} ApprovalMessage
 * @typedef {{ type: 'sentence', idx: number, text: string, emotion: string, audio: string|null, duration: number }} SentenceMessage
 */
/** window -> server */
export const ClientMsg = Object.freeze({
  CHAT: 'chat',
  AUDIO: 'audio',
  WAKE_AUDIO: 'wake_audio',
  APPROVE: 'approve',
  INTERRUPT: 'interrupt',
  PERSONA: 'persona',
  PRIVACY: 'privacy',
  SCREEN_CONTROL: 'screen_control',
  LOOK: 'look',
  POMODORO: 'pomodoro',
  GREET: 'greet',
  SPEECH_END: 'speech_end',
  WATCH: 'watch',
});
/** server -> window */
export const ServerMsg = Object.freeze({
  HELLO: 'hello',
  PRIVACY: 'privacy',
  TELEMETRY: 'telemetry',
  STATE: 'state',
  TOKEN: 'token',
  REPLY_START: 'reply_start',
  SENTENCE: 'sentence',
  EMOTION: 'emotion',
  DONE: 'done',
  ERROR: 'error',
  TOOL: 'tool',
  TOOL_RESULT: 'tool_result',
  APPROVAL: 'approval',
  MARKER: 'marker',
  TRANSCRIPT: 'transcript',
  WAKE: 'wake',
  AWAKE: 'awake',
  SLEEP: 'sleep',
  PERSONA: 'persona',
  LANGUAGE: 'language',
  SCREEN_CONTROL: 'screen_control',
  WATCH: 'watch',
  ANNOTATE: 'annotate',
  QUIT: 'quit',
});

/** What the assistant is doing right now. */
export const AgentState = Object.freeze({
  IDLE: 'idle',
  LISTENING: 'listening',
  TRANSCRIBING: 'transcribing',
  THINKING: 'thinking',
  LOOKING: 'looking',
  SPEAKING: 'speaking',
});

export const ToolName = Object.freeze({
  OPEN_APP: 'open_app',
  OPEN_URL: 'open_url',
  READ_CLIPBOARD: 'read_clipboard',
  SYSTEM_STATS: 'system_stats',
  LOOK_AT_SCREEN: 'look_at_screen',
  WINDOW_CONTROL: 'window_control',
  OPEN_PROJECT: 'open_project',
  SCREEN_TASK: 'screen_task',
  REMEMBER: 'remember',
  RECALL: 'recall',
  POMODORO: 'pomodoro',
  ADD_REMINDER: 'add_reminder',
  LIST_REMINDERS: 'list_reminders',
  CALENDAR: 'calendar',
  MEETING_ALERTS: 'meeting_alerts',
  WEB_SEARCH: 'web_search',
  DRAFT_MESSAGE: 'draft_message',
  SEND_MESSAGE: 'send_message',
  ASK_CLAUDE: 'ask_claude',
  ANNOTATE_SCREEN: 'annotate_screen',
});
