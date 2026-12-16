"""See the screen, decide ONE next action, perform it. Every task needs the user's permission first."""

from companion.actions.screen.accessibility import ax_elements, format_ax, parse_ax
from companion.actions.screen.annotate import box, find_control
from companion.actions.screen.apps import OS, activate, app_in_task, frontmost, installed_apps
from companion.actions.screen.capture import screens_differ, screenshot
from companion.actions.screen.input import KEYCODES, SHORTCUT_CODES, execute
from companion.actions.screen.planner import MAX_STEPS, describe, parse_action, plan, plan_ax, same_step, to_points, verify
from companion.actions.screen.policy import BLOCKED_APPS, BLOCKED_PATTERN, SENSITIVE_TITLE, check_allowed, needs_manual

__all__ = [
    "BLOCKED_APPS",
    "BLOCKED_PATTERN",
    "KEYCODES",
    "MAX_STEPS",
    "OS",
    "SENSITIVE_TITLE",
    "SHORTCUT_CODES",
    "activate",
    "box",
    "app_in_task",
    "ax_elements",
    "check_allowed",
    "describe",
    "execute",
    "find_control",
    "format_ax",
    "frontmost",
    "installed_apps",
    "needs_manual",
    "parse_action",
    "parse_ax",
    "plan",
    "plan_ax",
    "same_step",
    "screens_differ",
    "screenshot",
    "to_points",
    "verify",
]
