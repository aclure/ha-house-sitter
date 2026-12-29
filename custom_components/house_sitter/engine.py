"""What House Sitter does while it is on."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable, Coroutine
from datetime import date, datetime, time, timedelta
from fnmatch import fnmatchcase
import logging
import random
import shlex
from typing import Any

from homeassistant.const import (
    STATE_HOME,
    STATE_OFF,
    STATE_ON,
    STATE_STANDBY,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfLength,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance as location_distance
from homeassistant.util.unit_conversion import DistanceConverter

from .cameras import all_cameras
from .const import (
    DOMAIN,
    SETTINGS_SCHEMA,
    STORAGE_KEY,
    STORAGE_VERSION,
    parse_keys,
)

_LOGGER = logging.getLogger(__name__)

SIGNAL_UPDATE = f"{DOMAIN}_update"
LOCK_TIMEOUT = 90
TV_WAKE_SECONDS = 15
TV_WAKE_TIMEOUT = 45
TV_NIGHT_GAP = timedelta(minutes=3)
# One wrong position from a phone must not start House Sitter.
FAR_FOR = timedelta(minutes=10)
# These find something to play, so they are skipped once something plays.
# Full names, such as DPAD_CENTER, are always pressed.
FIND_KEYS = {
    "OK": "DPAD_CENTER",
    "UP": "DPAD_UP",
    "DOWN": "DPAD_DOWN",
    "LEFT": "DPAD_LEFT",
    "RIGHT": "DPAD_RIGHT",
}

AI_STRUCTURE = {
    "level": {
        "description": "Threat level",
        "required": True,
        "selector": {"select": {"options": ["none", "low", "medium", "high"]}},
    },
    "summary": {
        "description": "What is visible and where, in one or two sentences",
        "required": True,
        "selector": {"text": {}},
    },
}


class HouseSitterEngine:
    """Runs the lights, TVs, doors and cameras."""

    def __init__(self, hass: HomeAssistant, seed: str) -> None:
        """Set up empty state. Call async_load next."""
        self.hass = hass
        self.settings: dict[str, Any] = SETTINGS_SCHEMA({})
        self.active = False
        self.since: datetime | None = None
        self.log: deque[dict[str, str]] = deque(maxlen=50)
        # When the last person on the automatic start list left.
        self.away_since: datetime | None = None
        # Turned off while everyone is away: wait until someone has been home.
        self.auto_held = False
        self._far_since: datetime | None = None
        self._seed = seed
        self._tries = 0
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._unsubs: list[Callable[[], None]] = []
        self._unsub_start: Callable[[], None] | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._reset()

    def _reset(self) -> None:
        self._was_dark: bool | None = None
        self._outdoor_done: date | None = None
        self._tv_started: dict[str, date] = {}
        self._tv_stopped: dict[str, date] = {}
        self._tv_next: dict[str, datetime] = {}
        self._door_tried: dict[str, datetime] = {}
        self._door_told: dict[str, str] = {}
        self._door_busy: set[str] = set()
        self._camera_last: dict[str, datetime] = {}

    # ---- loading, saving, on and off -------------------------------------

    async def async_load(self) -> None:
        """Read the settings and start listening."""
        data = await self._store.async_load() or {}
        self.settings = SETTINGS_SCHEMA(data.get("settings", {}))
        self.active = bool(data.get("active"))
        self.since = dt_util.parse_datetime(data.get("since") or "")
        self.away_since = dt_util.parse_datetime(data.get("away_since") or "")
        self.auto_held = bool(data.get("auto_held"))
        self._listen()
        # Again when every camera is known.
        self._unsub_start = async_at_started(self.hass, self._started)

    @callback
    def _started(self, hass: HomeAssistant) -> None:
        self._listen()

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "settings": self.settings,
                "active": self.active,
                "since": self.since.isoformat() if self.since else None,
                "away_since": self.away_since.isoformat() if self.away_since else None,
                "auto_held": self.auto_held,
            }
        )

    async def async_set_settings(self, settings: dict[str, Any]) -> None:
        """Validate and save new settings. They apply at once."""
        old_people = set(self.settings["auto"]["people"])
        self.settings = SETTINGS_SCHEMA(settings)
        if set(self.settings["auto"]["people"]) != old_people:
            self.away_since = self._far_since = None
        self._track_away()
        await self._async_save()
        self._listen()
        async_dispatcher_send(self.hass, SIGNAL_UPDATE)

    async def async_set_active(self, active: bool, why: str = "") -> None:
        """Turn House Sitter on or off."""
        if active == self.active:
            return
        self.active = active
        self.since = dt_util.utcnow() if active else None
        self.auto_held = (
            not active
            and self.settings["auto"]["enabled"]
            and self.away_since is not None
        )
        self._cancel_tasks()
        self._reset()
        self._note("House Sitter turned " + ("on" if active else "off") + why)
        await self._async_save()
        async_dispatcher_send(self.hass, SIGNAL_UPDATE)

    @callback
    def async_unload(self) -> None:
        """Stop everything."""
        if self._unsub_start:
            self._unsub_start()
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._cancel_tasks()

    def _cancel_tasks(self) -> None:
        current = asyncio.current_task()
        for task in list(self._tasks):
            if task is not current:
                task.cancel()

    def _listen(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs = [
            async_track_time_change(self.hass, self._async_minute, second=0)
        ]
        if sensors := {s for item in self.cameras() for s in item["sensors"]}:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, list(sensors), self._camera_sensor
                )
            )
        people = {
            *self.settings["auto"]["people"],
            *self.settings["home"]["people"],
            *self.settings["arrival"]["people"],
        }
        if people:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, list(people), self._person_changed
                )
            )

    # ---- small helpers ----------------------------------------------------

    def cameras(self) -> list[dict[str, Any]]:
        """The cameras to watch, each with its sensors."""
        conf = self.settings["cameras"]
        if conf["all_cameras"]:
            return all_cameras(self.hass, conf["items"], conf["leave_out"])
        return conf["items"]

    def _note(self, text: str) -> None:
        self.log.appendleft({"time": dt_util.utcnow().isoformat(), "text": text})
        _LOGGER.debug(text)
        async_dispatcher_send(self.hass, SIGNAL_UPDATE)

    def _name(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)
        return state.name if state else entity_id

    def _on(self, entity_ids: list[str]) -> list[str]:
        return [e for e in entity_ids if self.hass.states.is_state(e, STATE_ON)]

    def _run(self, job: Coroutine[Any, Any, None]) -> None:
        task = self.hass.async_create_background_task(job, f"{DOMAIN} job")
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _call(self, service: str, data: dict[str, Any], **kwargs: Any) -> Any:
        """Call an action. A failure is noted and never stops the rest."""
        domain, name = service.split(".", 1)
        try:
            return await self.hass.services.async_call(
                domain, name, data, blocking=True, **kwargs
            )
        except Exception as err:  # noqa: BLE001 - any integration may fail
            _LOGGER.warning("%s failed: %s", service, err)
            self._note(f"{service} failed: {err}")
            return None

    async def _notify(self, message: str, image: str | None = None) -> None:
        for target in self.settings["notify"]:
            data: dict[str, Any] = {"title": "House Sitter", "message": message}
            if image and target.startswith("mobile_app_"):
                data["data"] = {"image": image}
            await self._call(f"notify.{target}", data)

    def _dark(self) -> bool:
        return self.hass.states.is_state("sun.sun", "below_horizon")

    def _at(self, day: date, clock: str, window: int, salt: str) -> datetime:
        """A time that varies from day to day, but survives a restart."""
        rng = random.Random(f"{self._seed}|{day}|{salt}")
        base = datetime.combine(
            day, time.fromisoformat(clock), dt_util.get_default_time_zone()
        )
        late = datetime.combine(day, time(23, 45), dt_util.get_default_time_zone())
        return max(base, min(base + timedelta(minutes=rng.uniform(0, window)), late))

    def _day_tv(self, tv: dict[str, Any]) -> dict[str, Any] | None:
        """The TV that this one takes over from at night, if any."""
        for other in self.settings["tv"]["items"]:
            if other["remote"] == tv["night_after"] and not other["night_after"]:
                return other
        return None

    def tv_times(self, tv: dict[str, Any], day: date) -> tuple[datetime, datetime]:
        """When a TV goes on, and when it goes off after that.

        A night TV fills the gap between the day TV going off and coming on again.
        """
        if day_tv := self._day_tv(tv):
            next_day = day + timedelta(days=1)
            return (
                self.tv_times(day_tv, day)[1] + TV_NIGHT_GAP,
                self.tv_times(day_tv, next_day)[0] - TV_NIGHT_GAP,
            )
        on_at = self._at(day, tv["start"], tv["start_window"], tv["remote"] + "on")
        off_at = self._at(day, tv["stop"], tv["stop_window"], tv["remote"] + "off")
        return on_at, max(on_at, off_at)

    def bedtime(self, day: date) -> datetime:
        """When the lights start going off on a day."""
        lights, tvs = self.settings["lights"], self.settings["tv"]
        if lights["follow_tv"] and tvs["enabled"] and tvs["items"]:
            last = max(
                self.tv_times(tv, day)[1] for tv in tvs["items"] if not self._day_tv(tv)
            )
            return last + timedelta(minutes=2)
        return self._at(day, lights["bedtime"], lights["bedtime_window"], "bedtime")

    def plan(self) -> list[dict[str, str]]:
        """Today's times, for the page."""
        today = dt_util.now().date()
        rows: list[tuple[datetime, str]] = []
        if self.settings["tv"]["enabled"]:
            for tv in self.settings["tv"]["items"]:
                on_at, off_at = self.tv_times(tv, today)
                if self._day_tv(tv):
                    off_at = self.tv_times(tv, today - timedelta(days=1))[1]
                rows.append((on_at, f"{self._name(tv['remote'])} on"))
                rows.append((off_at, f"{self._name(tv['remote'])} off"))
        lights = self.settings["lights"]
        if lights["enabled"] and (lights["indoor"] or lights["outdoor"]):
            rows.append((self.bedtime(today), "Lights start going off"))
        return [{"time": when.isoformat(), "text": text} for when, text in sorted(rows)]

    # ---- every minute -----------------------------------------------------

    async def _async_minute(self, now: datetime) -> None:
        self._track_away()
        if not self.active and (why := self._auto_reason()):
            await self.async_set_active(True, f": {why}")
            self._run(self._notify(f"House Sitter turned itself on: {why}."))
        if not self.active:
            return
        now = dt_util.as_local(now)
        if self.settings["lights"]["enabled"]:
            self._lights(now)
        if self.settings["tv"]["enabled"]:
            for tv in self.settings["tv"]["items"]:
                self._tv(tv, now)
        if self.settings["doors"]["enabled"]:
            for door in self.settings["doors"]["items"]:
                self._door(door, now)

    def _lights(self, now: datetime) -> None:
        conf = self.settings["lights"]
        dark, was_dark = self._dark(), self._was_dark
        self._was_dark = dark
        lit = self._on(conf["indoor"] + conf["outdoor"])

        if not dark:
            if was_dark and lit:
                self._note("Sunrise: lights off")
                self._run(self._switch(lit, False))
            return
        if now.hour < 12:
            return
        if now >= self.bedtime(now.date()):
            if lit:
                light = random.choice(lit)
                self._note(f"Bedtime: {self._name(light)} off")
                self._run(self._switch([light], False, random.uniform(0, 45)))
            return

        if self._outdoor_done != now.date():
            self._outdoor_done = now.date()
            if conf["outdoor"]:
                self._note("Dark outside: outdoor lights on")
                self._run(self._switch(conf["outdoor"], True))
        # "chance" is per 10 minutes and this runs every minute.
        if (
            conf["indoor"]
            and random.random() < 1 - (1 - conf["chance"] / 100.01) ** 0.1
        ):
            self._run(self._change_light(conf, random.uniform(0, 45)))

    async def _switch(self, lights: list[str], on: bool, wait: float = 0) -> None:
        await asyncio.sleep(wait)
        action = "turn_on" if on else "turn_off"
        await self._call(f"homeassistant.{action}", {"entity_id": lights})

    async def _change_light(self, conf: dict[str, Any], wait: float) -> None:
        await asyncio.sleep(wait)
        lit = self._on(conf["indoor"])
        pick = random.choice(conf["indoor"])
        if pick in lit:
            self._note(f"{self._name(pick)} off")
            await self._switch([pick], False)
            return
        if len(lit) >= conf["max_on"]:
            other = random.choice(lit)
            self._note(f"{self._name(other)} off")
            await self._switch([other], False)
            await asyncio.sleep(random.uniform(2, 10))
        self._note(f"{self._name(pick)} on")
        await self._switch([pick], True)

    def _adb_player(self, remote: str) -> str | None:
        """The media player of a Fire TV or other TV that is controlled by ADB.

        An ADB remote can't open apps or tell whether the TV is on. Its player can.
        """
        registry = er.async_get(self.hass)
        entry = registry.async_get(remote)
        if entry is None or entry.platform != "androidtv" or not entry.config_entry_id:
            return None
        for other in er.async_entries_for_config_entry(registry, entry.config_entry_id):
            if other.domain == "media_player":
                return other.entity_id
        return None

    def _tv_on(self, remote: str) -> bool:
        if player := self._adb_player(remote):
            state = self.hass.states.get(player)
            return state is not None and state.state not in (
                STATE_OFF,
                STATE_STANDBY,
                STATE_UNAVAILABLE,
                STATE_UNKNOWN,
            )
        return self.hass.states.is_state(remote, STATE_ON)

    def _tv(self, tv: dict[str, Any], now: datetime) -> None:
        remote, day = tv["remote"], now.date()
        on_at, off_at = self.tv_times(tv, day)
        settled = False
        if self._day_tv(tv):
            if now < on_at:
                day -= timedelta(days=1)
                on_at, off_at = self.tv_times(tv, day)
            rng = random.Random(f"{self._seed}|{day}|{remote}change")
            minutes = tv["change_for"] * rng.uniform(0.4, 1)
            settled = now >= on_at + timedelta(minutes=minutes)
        if now >= off_at:
            if self._tv_stopped.get(remote) != day:
                self._tv_stopped[remote] = day
                if self._tv_on(remote):
                    self._note(f"{self._name(remote)} off")
                    self._run(self._call("remote.turn_off", {"entity_id": remote}))
            return
        if now < on_at:
            return
        is_on = self._tv_on(remote)
        if self._tv_started.get(remote) != day:
            self._tv_started[remote] = day
            if settled and is_on:
                return
        elif settled or not is_on or now < self._tv_next.get(remote, now):
            return
        gap = tv["change_every"] * random.uniform(0.7, 1.3)
        self._tv_next[remote] = now + timedelta(minutes=gap)
        self._run(self._play(tv))

    def try_tv(self, remote: str) -> str | None:
        """Open the next thing on a TV now, to see whether it works."""
        for tv in self.settings["tv"]["items"]:
            if tv["remote"] == remote:
                things = tv["things"]
                thing = things[self._tries % len(things)] if things else None
                self._tries += 1
                self._run(self._play(tv, thing))
                return thing or ""
        return None

    async def _play(self, tv: dict[str, Any], thing: str | None = None) -> None:
        remote = tv["remote"]
        if not self._tv_on(remote):
            self._note(f"{self._name(remote)} on")
            if tv["wake"]:
                await self._wake(remote, tv["wake"])
            if not self._tv_on(remote):
                await self._call("remote.turn_on", {"entity_id": remote})
            await asyncio.sleep(TV_WAKE_SECONDS)
            if player := self._adb_player(remote):
                await self._refresh(player)
        if tv["things"]:
            thing = thing or random.choice(tv["things"])
            self._note(f"{self._name(remote)}: opening {thing}")
            await self._open(remote, thing)
            await self._press(tv, thing)

    async def _open(self, remote: str, thing: str) -> None:
        """Open a link or an app."""
        if not (player := self._adb_player(remote)):
            await self._call("remote.turn_on", {"entity_id": remote, "activity": thing})
        elif "://" in thing:
            link = f"am start -a android.intent.action.VIEW -d {shlex.quote(thing)}"
            await self._call(
                "remote.send_command", {"entity_id": remote, "command": link}
            )
        else:
            await self._call(
                "media_player.select_source", {"entity_id": player, "source": thing}
            )

    async def _press(self, tv: dict[str, Any], thing: str) -> None:
        """Press the buttons that start something in an app."""
        apps = self.settings["apps"]
        keys = next(
            (
                app["keys"]
                for app in apps["items"]
                if any(fnmatchcase(thing, a.strip()) for a in app["app"].split(","))
            ),
            "",
        )
        if not apps["enabled"] or not keys:
            return
        remote = tv["remote"]
        adb = self._adb_player(remote)
        for name, low, high in parse_keys(keys):
            count = random.randint(low, high)
            if name == "WAIT":
                await asyncio.sleep(count)
                continue
            if not self._tv_on(remote):
                return
            if not count or (name in FIND_KEYS and await self._playing(tv)):
                continue
            button = FIND_KEYS.get(name, name)
            await self._call(
                "remote.send_command",
                {
                    "entity_id": remote,
                    "command": f"input keyevent {button}" if adb else button,
                    "num_repeats": count,
                    "delay_secs": 0.6,
                },
            )
        if tv["player"] or adb:
            await asyncio.sleep(TV_WAKE_SECONDS)
            found = "is playing" if await self._playing(tv) else "did not start playing"
            self._note(f"{self._name(remote)}: {thing} {found}")

    async def _playing(self, tv: dict[str, Any]) -> bool:
        if not (player := tv["player"] or self._adb_player(tv["remote"])):
            return False
        await self._refresh(player)
        return self.hass.states.is_state(player, "playing")

    async def _refresh(self, entity_id: str) -> None:
        await self._call("homeassistant.update_entity", {"entity_id": [entity_id]})

    async def _wake(self, remote: str, wake: str) -> None:
        """Wake a TV that is off the network and wait until it answers."""
        action = "button.press" if wake.startswith("button.") else "script.turn_on"
        await self._call(action, {"entity_id": wake})
        for _ in range(TV_WAKE_TIMEOUT):
            state = self.hass.states.get(remote)
            if state and state.state != STATE_UNAVAILABLE:
                return
            await asyncio.sleep(1)

    # ---- doors ------------------------------------------------------------

    def _door(self, door: dict[str, Any], now: datetime) -> None:
        lock, conf = door["lock"], self.settings["doors"]
        state = self.hass.states.get(lock)
        if state and state.state == "locked":
            self._door_told.pop(lock, None)
            self._door_tried.pop(lock, None)
            return
        delay = timedelta(minutes=conf["delay"])
        if self.since and now - self.since < delay:
            return
        if state and now - state.last_changed < delay:
            return
        tried = self._door_tried.get(lock)
        if lock in self._door_busy or (
            tried and now - tried < timedelta(minutes=conf["retry"])
        ):
            return
        self._door_tried[lock] = now
        self._door_busy.add(lock)
        self._run(self._lock_door(door))

    async def _lock_door(self, door: dict[str, Any]) -> None:
        lock, sensor = door["lock"], door["sensor"]
        name = self._name(lock)
        try:
            state = self.hass.states.get(lock)
            if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                await self._door_problem(lock, f"{name} is not responding.")
                return
            if sensor and self.hass.states.is_state(sensor, STATE_ON):
                await self._door_problem(
                    lock, f"{name} was left unlocked because the door is open."
                )
                return
            await self._call("lock.lock", {"entity_id": lock})
            for _ in range(LOCK_TIMEOUT):
                if self.hass.states.is_state(lock, "locked"):
                    message = f"{name} was unlocked and is now locked."
                    self._note(message)
                    await self._notify(message)
                    return
                await asyncio.sleep(1)
            await self._door_problem(lock, f"{name} did NOT lock.")
        finally:
            self._door_busy.discard(lock)

    async def _door_problem(self, lock: str, message: str) -> None:
        """Report a problem once, not at every retry."""
        if self._door_told.get(lock) != message:
            self._door_told[lock] = message
            self._note(message)
            await self._notify(message)

    # ---- cameras ----------------------------------------------------------

    @callback
    def _camera_sensor(self, event: Event) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        conf = self.settings["cameras"]
        if not self.active or not conf["enabled"] or not old or not new:
            return
        if old.state != "off" or new.state != STATE_ON:
            return
        now = dt_util.utcnow()
        for item in self.cameras():
            if new.entity_id not in item["sensors"]:
                continue
            last = self._camera_last.get(item["camera"])
            if last and now - last < timedelta(minutes=conf["cooldown"]):
                continue
            self._camera_last[item["camera"]] = now
            self._run(self._check_camera(item, new.name))

    async def _check_camera(self, item: dict[str, Any], sensor_name: str) -> None:
        camera, conf = item["camera"], self.settings["cameras"]
        name = self._name(camera)
        # The minute in the name keeps at most 60 pictures per camera.
        file = f"{camera.split('.')[1]}_{dt_util.now():%M}.jpg"
        media = self.hass.config.media_dirs.get("local", "/media")
        await self._call(
            "camera.snapshot",
            {"entity_id": camera, "filename": f"{media}/house_sitter/{file}"},
        )
        level, message = "unchecked", f"{name}: {sensor_name}"
        for ai_task in filter(None, (conf["ai_task"], conf["ai_backup"])):
            answer = await self._call(
                "ai_task.generate_data",
                {
                    "entity_id": ai_task,
                    "task_name": "House Sitter camera check",
                    "instructions": self._ai_text(name, item["note"]),
                    "structure": AI_STRUCTURE,
                    "attachments": [
                        {
                            "media_content_id": f"media-source://camera/{camera}",
                            "media_content_type": "image/jpeg",
                        }
                    ],
                },
                return_response=True,
            )
            data = answer.get("data") if isinstance(answer, dict) else None
            if isinstance(data, dict) and data.get("level"):
                level = data["level"]
                message = f"{name} ({level}): {data.get('summary', '')}"
                break
        self._note(message)
        if level not in ("none", "low"):
            await self._notify(message, f"/media/local/house_sitter/{file}")

    @staticmethod
    def _ai_text(name: str, note: str) -> str:
        return (
            f"This is a snapshot from the {name} home security camera. "
            f"The residents are away on vacation. {note}\n"
            "A motion detector went off, but it is often wrong. Describe only what is "
            "clearly visible. Glare, shadows, plants and furniture are not people, "
            "vehicles or animals.\n"
            "Rate the threat. none: nothing there, or only an animal. low: a person or "
            "vehicle that looks routine. medium: an unknown person close to the house, "
            "lingering or looking around. high: someone trying doors or windows, "
            "climbing, masked or armed."
        )

    # ---- people -----------------------------------------------------------

    @callback
    def _track_away(self) -> None:
        """Keep track of since when everyone is away, and since when far away."""
        conf = self.settings["auto"]
        states = [self.hass.states.get(person) for person in conf["people"]]
        before = self.away_since, self.auto_held
        if not states or any(s and s.state == STATE_HOME for s in states):
            self.away_since = self._far_since = None
            self.auto_held = False
        elif not self._all_away(states):
            # Someone's place is unknown, for example after a restart.
            self._far_since = None
        else:
            if self.away_since is None:
                self.away_since = max(s.last_changed for s in states if s)
            distances = [self._meters_away(s) for s in states if s]
            limit = self._meters(conf["distance"])
            if any(meters is None or meters <= limit for meters in distances):
                self._far_since = None
            elif self._far_since is None:
                self._far_since = dt_util.utcnow()
        if before != (self.away_since, self.auto_held):
            self.hass.async_create_task(self._async_save())
            async_dispatcher_send(self.hass, SIGNAL_UPDATE)

    @staticmethod
    def _all_away(states: list[Any]) -> bool:
        return bool(states) and all(
            s and s.state not in (STATE_HOME, STATE_UNAVAILABLE, STATE_UNKNOWN)
            for s in states
        )

    def _auto_reason(self) -> str | None:
        """Why House Sitter should turn itself on now, if it should."""
        conf = self.settings["auto"]
        if not conf["enabled"] or self.auto_held or self.away_since is None:
            return None
        if not self._all_away([self.hass.states.get(p) for p in conf["people"]]):
            return None
        now, when = dt_util.utcnow(), conf["when"]
        hours, unit = conf["hours"], self.hass.config.units.length_unit
        reasons = []
        long = now - self.away_since >= timedelta(hours=hours)
        far = self._far_since is not None and now - self._far_since >= FAR_FOR
        if long and when != "distance":
            reasons.append(f"away for {hours} hour{'s' if hours > 1 else ''}")
        if far and when != "time":
            reasons.append(f"more than {conf['distance']:g} {unit} from home")
        if not reasons or (when == "both" and len(reasons) < 2):
            return None
        return "everyone is " + " and ".join(reasons)

    @callback
    def _person_changed(self, event: Event) -> None:
        old, new = event.data["old_state"], event.data["new_state"]
        self._track_away()
        if not old or not new:
            return
        home, arrival = self.settings["home"], self.settings["arrival"]
        if (
            self.active
            and home["enabled"]
            and new.entity_id in home["people"]
            and old.state != STATE_HOME
            and all(self.hass.states.is_state(p, STATE_HOME) for p in home["people"])
        ):
            self.hass.async_create_task(
                self.async_set_active(False, ": everyone is home")
            )
        if (
            arrival["enabled"]
            and arrival["lights"]
            and new.entity_id in arrival["people"]
            and self._dark()
            and new.state != STATE_HOME
            and self._near(new)
            and not self._near(old)
        ):
            self._note(f"{new.name} is almost home: lights on")
            self._run(self._switch(arrival["lights"], True))

    def _near(self, state: Any) -> bool:
        if state.state == STATE_HOME:
            return True
        meters = self._meters_away(state)
        limit = self._meters(self.settings["arrival"]["distance"])
        return meters is not None and meters <= limit

    def _meters_away(self, state: Any) -> float | None:
        """How far from home someone is, if their phone shares its location."""
        if state.attributes.get("latitude") is None:
            return None
        return location_distance(
            self.hass.config.latitude,
            self.hass.config.longitude,
            state.attributes.get("latitude"),
            state.attributes.get("longitude"),
        )

    def _meters(self, distance: float) -> float:
        """Turn a distance from the settings page into meters."""
        return DistanceConverter.convert(
            distance, self.hass.config.units.length_unit, UnitOfLength.METERS
        )
