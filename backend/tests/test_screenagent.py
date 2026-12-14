import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from companion.actions import screen as sa


def test_parse_action_variants():
    a = sa.parse_action('Sure!\n```json\n{"action": "click", "target": "Seven", "x": 320, "y": 610, "reason": "digit"}\n```')
    assert a["action"] == "click" and a["x"] == 320 and a["y"] == 610
    assert sa.parse_action('<think>hmm</think>{"action":"done","reason":"finished"}')["action"] == "done"
    assert sa.parse_action("no json at all")["action"] == "stuck"
    assert sa.parse_action('{"action": "format_disk"}')["action"] == "stuck"  # unknown actions are refused
    assert (
        sa.parse_action('{"action":"click","x":5000,"y":-3}')["x"] == 1000
        and sa.parse_action('{"action":"click","x":5000,"y":-3}')["y"] == 0
    )


def test_coordinates_map_to_points():
    assert sa.to_points({"x": 500, "y": 250}, 1512, 982) == (756.0, 245.5)


def test_safety_lists():
    assert sa.needs_manual("Sign in to your account") and sa.needs_manual("Chase Bank - Payment") and not sa.needs_manual("Calculator")
    assert {"terminal", "1password", "system settings"} <= sa.BLOCKED_APPS


def test_describe():
    assert sa.describe({"action": "click", "target": "Send"}, 1, 1) == "Click “Send”"
    assert sa.describe({"action": "key", "key": "cmd+l"}, 1, 1) == "Press cmd+l"


def test_same_step_detection():
    a = {"action": "click", "x": 378, "y": 707}
    assert sa.same_step({"action": "click", "x": 390, "y": 700}, a)
    assert not sa.same_step({"action": "click", "x": 700, "y": 100}, a)
    assert not sa.same_step({"action": "type", "text": "x"}, a)
    assert sa.same_step({"action": "type", "text": "hi"}, {"action": "type", "text": "hi"})
    assert not sa.same_step(a, None)


def test_app_named_in_task():
    apps = ["Microsoft Teams", "Teams", "Calculator", "Safari", "Notes", "Slack"]
    assert sa.app_in_task("click the number 5 on the Calculator on my screen", apps) == "Calculator"
    assert sa.app_in_task("open microsoft teams and click calendar", apps) == "Microsoft Teams"
    assert sa.app_in_task("scroll down", apps) is None
    assert sa.app_in_task("click the Notesbook link", apps) is None  # whole-word match only
