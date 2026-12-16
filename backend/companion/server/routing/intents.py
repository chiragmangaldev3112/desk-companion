"""What did the user ask for? Patterns for the requests that are routed without letting the model choose."""

import json
import re

from companion import config
from companion.actions import messaging
from companion.ai import ollama

LANG_VERB = re.compile(r"\b(speak|talk|reply|respond|answer|switch|change|go|back|use|say|converse)\b|बोलो|बात|bolo|baat|बोल", re.I)
LANG_WORD = re.compile("|".join(sorted(map(re.escape, config.LANG_WORDS), key=len, reverse=True)), re.I)
LANG_AUTO = re.compile(r"\b(auto(?:matic)?(?:ally)?|any language|both languages)\b", re.I)
SEARCH = re.compile(
    r"^\s*(?:please\s+|can you\s+|could you\s+)?(?:(?:search|google|look\s*up|find(?:\s+out)?)\b"
    r"(?:\s+(?:on\s+)?(?:the\s+)?(?:web|internet|google|online|globally|global))?(?:\s+(?:for|about|on))?)[\s:,]+(?P<q>.{3,}?)\s*[.?!]?\s*$",
    re.I | re.S,
)
WATCH = re.compile(
    r"^\W*(?:(?:ok|okay|hey|please|can you|could you|would you|will you|atlas|kai|leo|max|sage|rex)\W+)*"
    r"(?:(?:start|begin|turn on|enable)\s+(?:screen\s+watch(?:ing)?|watch\s+mode|watching\s+my\s+screen)|watch\s+my\s+screen|keep\s+an\s+eye\s+on\s+my\s+screen"
    r"|(?P<off>(?:stop|end|quit|turn off|disable)\s+(?:screen\s+watch(?:ing)?|watch\s+mode|watching(?:\s+(?:my|the)\s+screen)?)))"
    r"(?:\s+(?:please|now|for me))*\W*$",
    re.I,
)
ACTION = re.compile(
    r"point|highlight|annotate|where is|click|type|scroll|press|tap|navigate|fill|remind|meeting|calendar|schedule|agenda|call|event|open|launch|start|run|search|google|look|find|screen|see|clipboard|copy|cpu|ram|memory|battery|stats|system|timer|pomodoro|focus|remind|"
    r"remember|recall|forget|draft|message|send|text|slack|teams|chat|project|code|claude|window|minimi|desktop|browse|website|url|http|news|"
    r"weather|latest|today|price|score|internet|web|खोल|खोज|भेज|संदेश|स्क्रीन|टाइमर|मेसेज|याद",
    re.I,
)
SCREEN = re.compile(
    r"what(?:'s| is)(?: currently)? on (?:my |the )?screen|(?:look|see|read|check) (?:at )?(?:my |the )?screen|what (?:do|can) you see|स्क्रीन पर क्या",
    re.I,
)
YW = r"(?:yes|yeah|yep|yup|sure|ok(?:ay)?|send(?: it)?|go ahead|do it|confirm(?:ed)?|approve[d]?|please(?: do)?|haan|हाँ|हां|भेज दो|भेजो)"
YES = re.compile(rf"^\W*{YW}(?:\W+{YW})?\W*$", re.I)
NO = re.compile(r"^\W*(?:no|nope|cancel|don'?t(?: send)?|stop|never ?mind|abort|nahi|नहीं|रुको|मत भेजो)\W*$", re.I)
END = re.compile(
    r"^\W*(?:ok(?:ay)?\W+)?(?:that'?s (?:all|it)|that is all|thanks?,? (?:that'?s all|bye)|good ?bye|bye|stop listening|go to sleep|बस(?: इतना ही)?|अलविदा)\W*$",
    re.I,
)
NOISE = re.compile(r"^\W*(?:thank you|thanks|thanks for watching|you|bye|okay|ok|hmm+|uh+|um+|ah+|oh+|yeah)?\W*$", re.I)
APP = r"slack|teams|microsoft teams|ms teams|google chat|gchat"
SENDMSG = re.compile(
    rf"^\W*(?:please\s+)?(?:send|write|post|drop)\s+(?:a\s+|an\s+)?(?:(?P<a1>{APP})\s+)?(?:message|msg|dm|text)\s+to\s+(?P<to>.+?)"
    rf"(?:\s+(?:on|in|via|over)\s+(?P<a2>{APP}))?\s*(?:[,:]|\bsaying\b|\bthat says\b|\bto say\b|\bthat\b|\bwith\b)\s*(?P<text>.+?)\s*$",
    re.I | re.S,
)
ALLSTEPS = re.compile(
    r"^\W*(?:do (?:it )?all|all steps|always|until i turn it off|keep going|do everything|everything|go on|continue)\W*$", re.I
)
SCREENACT = re.compile(
    r"^\W*(?:please\s+|can you\s+|could you\s+)?(?:(?:double|right)[- ]?click|click|tap|press|scroll|type)\b.+|\b(?:on|in) (?:my |the )?(?:screen|computer|mac)\b.*\b(?:click|type|do|open|go|find|send|fill)\b",
    re.I | re.S,
)
REMIND = re.compile(
    r"^\W*(?:please\s+)?(?:remind me|set (?:a )?reminder|add (?:a )?reminder|add (?:this )?to (?:my )?reminders?|save (?:a )?reminder)\b[\s,:]*(?:to\s+|about\s+|that\s+|for\s+)?(?P<body>.{3,})$",
    re.I | re.S,
)
CAL = re.compile(
    r"\b(?:what(?:'s| is| are)|do i have|any|show|tell me|check|read)\b.*\b(?:meetings?|calls?|calendar|schedule|agenda|events?|appointments?)\b|\b(?:next|upcoming)\s+(?:meeting|call|event)\b|\bmy (?:meetings?|calls?|calendar|agenda) (?:today|tomorrow)\b",
    re.I,
)
ALERTS = re.compile(r"\b(alert|notify|warn|remind|tell|let) me\b.*\b(meetings?|calls?)\b|\b(meeting|call) (?:alerts?|reminders?)\b", re.I)
SENDNOTEXT = re.compile(
    rf"^\W*(?:please\s+)?(?:(?:send|write|post|drop)\s+(?:a\s+|an\s+)?(?:(?P<a1>{APP})\s+)?(?:message|msg|dm|text)(?:\s+(?:on|in|via|over)\s+(?P<a2>{APP}))?\s+to\s+(?P<to1>.+?)"
    rf"|(?:message|ping|dm|text)\s+(?P<to2>.+?))(?:\s+(?:on|in|via|over)\s+(?P<a3>{APP}))?\s*[.?!]?\s*$",
    re.I,
)
MSGINTENT = re.compile(
    r"\b(?:send|message|msg|ping|dm|text|tell|write|post|drop|notify|inform|let .{1,30} know)\b.*\b(?:slack|teams|google chat|gchat|hangouts)\b|\b(?:slack|teams|google chat|gchat)\b.*\b(?:send|message|msg|ping|dm|tell|write|notify)\b|^\W*(?:slack|teams)\s+(?!is\b|was\b|has\b|and\b|or\b|the\b|on\b|in\b|app\b)[\w@.]+\s+\S+",
    re.I | re.S,
)
MSGQUESTION = re.compile(r"^\W*(?:how|what|why|when|where|who|can i|do i|is it|are there|does)\b", re.I)
EXTRACT = """Extract a chat message request from the user's sentence. Reply with ONLY JSON:
{"app": "slack"|"teams"|"google chat"|null, "to": "<person name, email, or channel>"|null, "text": "<the exact message to send, in the user's own voice>"|null}
Rules: "text" is only what should be delivered ("tell Sam I'll be late" -> "I'll be late"); null if the user did not say what to send. Do not invent text.
Sentence: """


async def extract_message(user_text: str) -> dict | None:
    body = ollama.request(
        config.LOCAL_CHAT_MODEL,
        [{"role": "user", "content": EXTRACT + user_text}],
        keep_alive=config.KEEP_ALIVE,
        format="json",
        options={"temperature": 0, "num_predict": 120},
    )
    try:
        d = json.loads((await ollama.chat(body, timeout=60))["content"])
    except Exception:
        return None
    app_ = messaging.norm_app(str(d.get("app") or ""))
    to, text = str(d.get("to") or "").strip(" ,."), str(d.get("text") or "").strip()
    if not app_ or not to or len(to) > 60:
        return None
    return {"app": app_, "to": to, "text": text[:600]}


KILL = re.compile(
    r"^\W*(?:please\s+|hey\s+\w+,?\s+)?(?:kill\s*(?:your\s*self|yourself)|shut\s*(?:yourself\s*)?down(?:\s+everything)?|terminate\s*(?:yourself|everything)|quit\s+everything|exit\s+completely|stop\s+everything\s+and\s+(?:quit|exit))\W*$",
    re.I,
)
PRIVACY = re.compile(r"^\W*(?:(?:turn|switch)\s+)?(?:(on|off|enable|disable)\s+)?privacy mode(?:\s+(on|off))?\W*$", re.I)
REMEMBER = re.compile(r"^\s*(?:please\s+)?(?:remember|note|don'?t forget)(?:\s+that)?[\s:,]+(.{3,})$", re.I | re.S)
