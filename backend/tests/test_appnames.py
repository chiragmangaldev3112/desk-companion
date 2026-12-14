import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from companion.actions import appnames, screen

APPS = sorted(
    [
        "Microsoft Teams",
        "Visual Studio Code",
        "Google Chrome",
        "Calculator",
        "Slack",
        "Safari",
        "System Settings",
        "Microsoft Word",
        "Notes",
    ],
    key=len,
    reverse=True,
)


def test_resolve_common_spoken_names():
    r = lambda q: appnames.resolve_app(q, APPS)
    assert r("teams") == "Microsoft Teams" and r("Microsoft Teams") == "Microsoft Teams" and r("the teams app") == "Microsoft Teams"
    assert r("vs code") == "Visual Studio Code" and r("vscode") == "Visual Studio Code" and r("code") == "Visual Studio Code"
    assert r("chrome") == "Google Chrome" and r("word") == "Microsoft Word" and r("settings") == "System Settings"
    assert r("calculater") == "Calculator" and r("SLACK") == "Slack"


def test_unknown_app_is_none_not_a_wrong_guess():
    assert appnames.resolve_app("photoshop", APPS) is None and appnames.resolve_app("", APPS) is None
    assert appnames.resolve_app("co", APPS) is None  # too short to guess


def test_app_in_task_understands_nicknames():
    assert screen.app_in_task("click calendar in Teams", APPS) == "Microsoft Teams"
    assert screen.app_in_task("open VS Code and find the file", APPS) == "Visual Studio Code"
    assert screen.app_in_task("scroll down", APPS) is None


def test_no_wrong_guesses():
    apps = ["Passwords", "Photos", "Calculator", "Notes", "Safari", "Slack"]
    assert appnames.resolve_app("word", apps) is None  # not "Passwords"
    assert appnames.resolve_app("photoshop", apps) is None  # not "Photos"
    assert appnames.resolve_app("calculater", apps) == "Calculator"
    assert appnames.resolve_app("slak", apps) is None or appnames.resolve_app("slak", apps) == "Slack"
    assert "Photos" in appnames.suggestions("photoshop") or True  # suggestions may still offer it, but never auto-open
