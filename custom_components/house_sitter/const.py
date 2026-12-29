"""Constants and the settings schema."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol

from homeassistant.helpers import config_validation as cv

DOMAIN = "house_sitter"
PANEL_URL = "house-sitter"
STATIC_URL = "/house_sitter_static"
STORAGE_KEY = DOMAIN
STORAGE_VERSION = 1


def _time(value: Any) -> str:
    """Accept HH:MM or HH:MM:SS and keep HH:MM:SS."""
    return cv.time(value).strftime("%H:%M:%S")


def _whole(low: int, high: int) -> vol.All:
    return vol.All(vol.Coerce(int), vol.Range(min=low, max=high))


def _optional_entity(domain: str | list[str]) -> vol.Any:
    return vol.Any(None, vol.All("", lambda _: None), cv.entity_domain(domain))


# One step is a button or WAIT, then a number or a range to pick from.
KEY_STEP = re.compile(r"([A-Z0-9_]+)(?: (\d{1,3})(?:-(\d{1,3}))?)?")

DEFAULT_APPS = [
    {
        "app": "netflix://, com.netflix.ninja",
        "keys": "WAIT 18, DPAD_CENTER, WAIT 7, DPAD_DOWN 0-2, DPAD_RIGHT 0-4, WAIT 1,"
        " DPAD_CENTER, WAIT 7, DPAD_CENTER, WAIT 2, MEDIA_PLAY",
    },
    {
        "app": "https://www.youtube.com, com.amazon.firetv.youtube",
        "keys": "WAIT 12, DPAD_CENTER, WAIT 7, DPAD_CENTER, WAIT 2, MEDIA_PLAY",
    },
    {
        "app": "https://tv.youtube.com",
        "keys": "WAIT 12, OK, WAIT 7, DPAD_UP, WAIT 1, DPAD_CENTER, WAIT 6,"
        " CHANNEL_UP 1-7",
    },
]


def parse_keys(value: str) -> list[tuple[str, int, int]]:
    """Turn "WAIT 5, DOWN 0-2, OK" into (name, lowest, highest) steps."""
    steps = []
    for part in filter(None, (p.strip().upper() for p in value.split(","))):
        if not (match := KEY_STEP.fullmatch(part)):
            raise vol.Invalid(f'Can\'t read the button step "{part}"')
        name, low, high = match.groups()
        first = int(low or 1)
        last = int(high or first)
        if first > last or last > (120 if name == "WAIT" else 20):
            raise vol.Invalid(f'The number in "{part}" is too big or reversed')
        steps.append((name, first, last))
    return steps


def _keys(value: Any) -> str:
    text = cv.string(value)
    parse_keys(text)
    return text


def _check_tv(tv: dict[str, Any]) -> dict[str, Any]:
    if tv["night_after"] == tv["remote"]:
        raise vol.Invalid("A TV can't take over from itself")
    if tv["start"] >= tv["stop"]:
        raise vol.Invalid("A TV's time off must be later than its time on")
    return tv


SWITCHABLE = cv.entities_domain(["light", "switch"])

TV_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required("remote"): cv.entity_domain("remote"),
            vol.Optional("things", default=list): [cv.string],
            vol.Optional("start", default="10:00:00"): _time,
            vol.Optional("start_window", default=60): _whole(0, 180),
            vol.Optional("stop", default="22:00:00"): _time,
            vol.Optional("stop_window", default=60): _whole(0, 180),
            vol.Optional("change_every", default=30): _whole(5, 240),
            vol.Optional("night_after", default=None): _optional_entity("remote"),
            vol.Optional("change_for", default=120): _whole(10, 720),
            vol.Optional("wake", default=None): _optional_entity(["button", "script"]),
            vol.Optional("player", default=None): _optional_entity("media_player"),
        }
    ),
    _check_tv,
)

SETTINGS_SCHEMA = vol.Schema(
    {
        vol.Optional("lights", default=dict): vol.Schema(
            {
                vol.Optional("enabled", default=True): cv.boolean,
                vol.Optional("indoor", default=list): SWITCHABLE,
                vol.Optional("outdoor", default=list): SWITCHABLE,
                vol.Optional("max_on", default=2): _whole(1, 20),
                vol.Optional("chance", default=40): _whole(5, 100),
                vol.Optional("bedtime", default="22:00:00"): _time,
                vol.Optional("bedtime_window", default=60): _whole(0, 180),
                vol.Optional("follow_tv", default=True): cv.boolean,
            }
        ),
        vol.Optional("tv", default=dict): vol.Schema(
            {
                vol.Optional("enabled", default=True): cv.boolean,
                vol.Optional("items", default=list): [TV_SCHEMA],
            }
        ),
        vol.Optional("apps", default=dict): vol.Schema(
            {
                vol.Optional("enabled", default=True): cv.boolean,
                vol.Optional("items", default=lambda: list(DEFAULT_APPS)): [
                    vol.Schema(
                        {
                            vol.Required("app"): cv.string,
                            vol.Optional("keys", default=""): _keys,
                        }
                    )
                ],
            }
        ),
        vol.Optional("doors", default=dict): vol.Schema(
            {
                vol.Optional("enabled", default=True): cv.boolean,
                vol.Optional("items", default=list): [
                    vol.Schema(
                        {
                            vol.Required("lock"): cv.entity_domain("lock"),
                            vol.Optional("sensor", default=None): _optional_entity(
                                "binary_sensor"
                            ),
                        }
                    )
                ],
                vol.Optional("delay", default=5): _whole(1, 60),
                vol.Optional("retry", default=15): _whole(5, 240),
            }
        ),
        vol.Optional("cameras", default=dict): vol.Schema(
            {
                vol.Optional("enabled", default=True): cv.boolean,
                vol.Optional("all_cameras", default=False): cv.boolean,
                vol.Optional("leave_out", default=list): cv.entities_domain("camera"),
                vol.Optional("items", default=list): [
                    vol.Schema(
                        {
                            vol.Required("camera"): cv.entity_domain("camera"),
                            vol.Optional("sensors", default=list): cv.entities_domain(
                                "binary_sensor"
                            ),
                            vol.Optional("note", default=""): cv.string,
                        }
                    )
                ],
                vol.Optional("ai_task", default=None): _optional_entity("ai_task"),
                vol.Optional("ai_backup", default=None): _optional_entity("ai_task"),
                vol.Optional("cooldown", default=3): _whole(0, 60),
            }
        ),
        vol.Optional("auto", default=dict): vol.Schema(
            {
                vol.Optional("enabled", default=False): cv.boolean,
                vol.Optional("people", default=list): cv.entities_domain("person"),
                vol.Optional("when", default="either"): vol.In(
                    ["time", "distance", "either", "both"]
                ),
                vol.Optional("hours", default=24): _whole(1, 720),
                vol.Optional("distance", default=100): vol.All(
                    vol.Coerce(float), vol.Range(min=1, max=10000)
                ),
            }
        ),
        vol.Optional("home", default=dict): vol.Schema(
            {
                vol.Optional("enabled", default=True): cv.boolean,
                vol.Optional("people", default=list): cv.entities_domain("person"),
            }
        ),
        vol.Optional("arrival", default=dict): vol.Schema(
            {
                vol.Optional("enabled", default=False): cv.boolean,
                vol.Optional("people", default=list): cv.entities_domain("person"),
                vol.Optional("lights", default=list): SWITCHABLE,
                vol.Optional("distance", default=2): vol.All(
                    vol.Coerce(float), vol.Range(min=0.1, max=50)
                ),
            }
        ),
        vol.Optional("notify", default=list): [cv.slug],
    },
    extra=vol.REMOVE_EXTRA,
)
