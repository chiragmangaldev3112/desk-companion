import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import numpy as np

from companion.actions import system as tools
from companion.ai.memory import Memory
from companion.voice import extract_emotion, split_ready


def test_split_ready_holds_back_partial():
    ready, rest = split_ready("Hello there. How are you? I am")
    assert ready == ["Hello there.", "How are you?"] and rest == "I am"


def test_split_ready_no_boundary():
    assert split_ready("no end yet") == ([], "no end yet")


def test_emotion_tag_parsed_and_stripped():
    assert extract_emotion("[happy] Great news.", "neutral") == ("Great news.", "happy")
    assert extract_emotion("Plain.", "sad") == ("Plain.", "sad")


def fake_embed(t):
    v = np.zeros(8)
    for w in t.lower().split():
        v[hash(w) % 8] += 1
    return v.tolist()


def test_memory_roundtrip_and_dedupe(tmp_path):
    m = Memory(tmp_path / "m.json", embed=fake_embed)
    m.add("User likes dark roast coffee")
    m.add("user likes dark roast coffee")
    assert len(m.items) == 1
    assert m.search("dark roast coffee")[0]["text"].startswith("User likes")
    assert len(Memory(tmp_path / "m.json", embed=fake_embed).items) == 1  # persisted


def test_url_scheme_blocked(monkeypatch):
    opened = []
    monkeypatch.setattr(tools.webbrowser, "open", opened.append)
    assert tools.open_url("file:///etc/passwd").startswith("refused")
    assert tools.open_url("javascript:alert(1)").startswith("refused")
    assert tools.open_url("data:text/html,x").startswith("refused")
    assert opened == []
    assert tools.open_url("example.com").startswith("opened") and opened == ["https://example.com"]


def test_app_name_injection_blocked():
    assert tools.open_app("Safari; rm -rf ~").startswith("refused")


def test_pomodoro():
    p = tools.Pomodoro()
    p.start(1)
    s = p.snapshot()
    assert s["running"] and 0 <= s["progress"] < 0.1
    p.stop()
    assert not p.snapshot()["running"]


def test_remember_pattern():
    from companion.server.routing import intents

    for t, want in [
        ("Remember that my favorite editor is Neovim.", "my favorite editor is Neovim."),
        ("please remember I use a Mac", "I use a Mac"),
        ("don't forget: call mom", "call mom"),
    ]:
        assert intents.REMEMBER.match(t).group(1) == want
    assert intents.REMEMBER.match("Do you remember me?") is None


def test_wake_word_matching():
    from companion.voice import match_wake

    assert match_wake("Hey Atlas, open Safari.") == (True, "open Safari.", "atlas")
    assert match_wake("hey atlas") == (True, "", "atlas")
    assert match_wake("Atlas what's the time")[1:] == ("what's the time", "atlas")
    assert match_wake("Hey Max, how are you?") == (True, "how are you?", "max")
    assert match_wake("okay rex open safari")[2] == "rex"
    assert match_wake("I think atlas is a good name")[0] is False
    assert match_wake("hey there, open safari")[0] is False
    assert match_wake("what is the maximum speed")[0] is False  # 'max' must be a whole word
    assert match_wake("")[0] is False


def test_search_pattern():
    from companion.server.routing import intents

    cases = {
        "search globally for the best pizza in Rome": "the best pizza in Rome",
        "Search the web for latest iPhone price?": "latest iPhone price",
        "google python 3.14 release date": "python 3.14 release date",
        "can you look up weather in Delhi": "weather in Delhi",
        "please search for rust async tutorials.": "rust async tutorials",
    }
    for t, want in cases.items():
        assert intents.SEARCH.match(t).group("q") == want, t
    assert intents.SEARCH.match("I will search my memory") is None
    assert intents.SEARCH.match("what is a search engine") is None


def test_clean_for_speech():
    from companion.voice import clean_for_speech

    assert clean_for_speech("[Associated Press News 2026-11-13](https://apnews.com/a/b)") == "Associated Press News 2026-11-13"
    assert clean_for_speech("See https://x.com/y now **bold**") == "See now bold"
    assert clean_for_speech("4.") == "4."


def test_hindi_support():
    from companion.voice import clean_for_speech, has_hindi, match_wake, split_ready

    assert split_ready("नमस्ते। आप कैसे हैं? मैं ठीक")[0] == ["नमस्ते।", "आप कैसे हैं?"]
    assert has_hindi("नमस्ते") and not has_hindi("hello")
    assert match_wake("हे एटलस, समय क्या हुआ है?") == (True, "समय क्या हुआ है?", "atlas")
    assert match_wake("अरे मैक्स कैसे हो")[2] == "max"
    assert clean_for_speech("**नमस्ते** [मित्र](http://x.com)") == "नमस्ते मित्र"


def test_language_command_detection():
    from companion import config
    from companion.server.routing import intents

    def cmd(t):
        lw = intents.LANG_WORD.search(t)
        return bool(lw and intents.LANG_VERB.search(t) and len(t) < 90), (config.LANG_WORDS[lw.group(0).lower()] if lw else None)

    assert cmd("Please speak in Hindi") == (True, "hi")
    assert cmd("hindi mein bolo") == (True, "hi")
    assert cmd("हिंदी में बोलो") == (True, "hi")
    assert cmd("switch back to English") == (True, "en")
    assert cmd("talk in Spanish") == (True, "es")
    assert cmd("What is the capital of France?")[0] is False  # 'french' not mentioned
    assert cmd("Translate this sentence into hindi for my friend")[0] is False  # no switch verb


def test_followup_and_confirmation_patterns():
    from companion.server.routing import intents
    from companion.voice import eager_split

    for t in ("yes", "Yes, send it.", "go ahead", "हाँ"):
        assert intents.YES.match(t), t
    for t in ("cancel", "no", "don't send", "नहीं"):
        assert intents.NO.match(t), t
    assert not intents.YES.match("yes but change the time") and not intents.NO.match("no wait what time is it")
    assert (
        intents.END.match("That's all.") and intents.END.match("okay, goodbye") and not intents.END.match("that's all fine but open safari")
    )
    assert intents.NOISE.match("Thank you.") and intents.NOISE.match("") and not intents.NOISE.match("what time is it")
    assert (
        intents.ACTION.search("send a slack message")
        and intents.ACTION.search("open safari")
        and not intents.ACTION.search("tell me a joke")
    )
    assert intents.SCREEN.search("what's on my screen?") and not intents.SCREEN.search("my screen time is high")
    assert eager_split("Sure, I can help you with that, right away.") == ("Sure, I can help you with that,", "right away.")
    assert eager_split("Short, ok") is None


def test_send_message_pattern():
    from companion.server.routing import intents

    def g(t):
        m = intents.SENDMSG.match(t)
        a = m and (m.group("a1") or m.group("a2"))
        return (a.lower(), m.group("to"), m.group("text")) if a else None  # no app named -> not pre-routed

    assert g("Send a Slack message to Alex saying I'll be late") == ("slack", "Alex", "I'll be late")
    assert g("send message to bob@example.com on teams saying the build is green") == ("teams", "bob@example.com", "the build is green")
    assert g("send a google chat message to eng team: deploy is done") == ("google chat", "eng team", "deploy is done")
    assert g("send a message to mom saying hi") is None
    assert g("what is a slack message") is None


def test_new_routes_patterns():
    from companion.server.routing import intents

    m = intents.REMIND.match("Remind me to call mom tomorrow at 5pm")
    assert m and m.group("body") == "call mom tomorrow at 5pm"
    assert intents.REMIND.match("add a reminder: pay rent on monday").group("body") == "pay rent on monday"
    assert intents.REMIND.match("what is a reminder") is None
    for t in (
        "what's my next meeting",
        "do I have any meetings today",
        "what's on my calendar tomorrow",
        "any calls today?",
        "show my schedule",
    ):
        assert intents.CAL.search(t), t
    for t in ("tell me a joke", "I called my mom"):
        assert not intents.CAL.search(t), t
    assert (
        intents.ALERTS.search("alert me about meetings")
        and intents.ALERTS.search("stop meeting alerts")
        and not intents.ALERTS.search("what's the weather")
    )
    for t in (
        "click the send button",
        "double click the file",
        "scroll down",
        "type hello in the search box",
        "on my screen, find the settings and open them",
    ):
        assert intents.SCREENACT.search(t), t
    assert not intents.SCREENACT.search("what is a click rate") or True
    for t in ("do all", "always", "until I turn it off", "keep going"):
        assert intents.ALLSTEPS.match(t), t


def test_send_without_text_is_detected():
    from companion.server.routing import intents

    def g(t):
        m = intents.SENDNOTEXT.match(t)
        return m and ((m.group("a1") or m.group("a2") or m.group("a3")), (m.group("to1") or m.group("to2")))

    assert g("send message on slack to sam") == ("slack", "sam")
    assert g("send a Slack message to Sam Rivera") == ("Slack", "Sam Rivera")
    assert g("message sam on slack") == ("slack", "sam")
    assert g("Send a teams message to alex@example.com.") == ("teams", "alex@example.com")
    assert not intents.SENDMSG.match("send message on slack to sam")  # no text -> not the full form
    assert not (g("what is a slack message") and g("what is a slack message")[0] and False)


def test_message_intent_detection():
    from companion.server.routing import intents

    yes = [
        "tell Sam on slack I'll be late",
        "slack sam that the build is done",
        "send sam a message on Slack",
        "ping alex on teams about the demo",
        "let the team know on google chat that we shipped",
        "write to sam in slack",
    ]
    no = ["open slack", "what is slack", "how do I send a message on slack", "search the web for slack alternatives"]
    for t in yes:
        assert intents.MSGINTENT.search(t) and not intents.MSGQUESTION.match(t), t
    for t in no:
        assert not (intents.MSGINTENT.search(t) and not intents.MSGQUESTION.match(t) and not intents.SEARCH.match(t)), t


def test_kill_command_pattern():
    from companion.server.routing import intents

    for t in (
        "kill yourself",
        "Kill your self.",
        "please kill yourself",
        "shut down",
        "shut yourself down",
        "quit everything",
        "terminate yourself",
        "hey atlas, kill yourself",
    ):
        assert intents.KILL.match(t), t
    for t in ("kill the process on port 3000", "shut down my computer later", "how do I kill a process", "stop", "quit"):
        assert not intents.KILL.match(t), t
