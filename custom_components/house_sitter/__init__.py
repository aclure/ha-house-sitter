"""House Sitter: makes an empty house look lived in and keeps an eye on it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN, PANEL_URL, STATIC_URL
from .engine import SIGNAL_UPDATE, HouseSitterEngine

type HouseSitterConfigEntry = ConfigEntry[HouseSitterEngine]

PLATFORMS = [Platform.SWITCH]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the parts that last until Home Assistant restarts."""
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False)]
    )
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_save)
    websocket_api.async_register_command(hass, ws_try)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: HouseSitterConfigEntry) -> bool:
    """Start the engine and add the page to the left menu."""
    engine = HouseSitterEngine(hass, entry.entry_id)
    await engine.async_load()
    entry.runtime_data = engine
    entry.async_on_unload(engine.async_unload)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    version = (await async_get_integration(hass, DOMAIN)).version
    # The file time makes browsers fetch the page again when it changes.
    page = Path(__file__).parent / "frontend" / "panel.js"
    changed = int((await hass.async_add_executor_job(page.stat)).st_mtime)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="house-sitter-panel",
        module_url=f"{STATIC_URL}/panel.js?v={version}-{changed}",
        sidebar_title="House Sitter",
        sidebar_icon="mdi:palm-tree",
        require_admin=True,
    )
    entry.async_on_unload(lambda: frontend.async_remove_panel(hass, PANEL_URL))
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: HouseSitterConfigEntry
) -> bool:
    """Remove the switch. The rest is removed by async_on_unload."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _engine(hass: HomeAssistant) -> HouseSitterEngine | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    return None


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): "house_sitter/subscribe"})
@callback
def ws_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Send the settings and status now and after every change."""
    if _engine(hass) is None:
        connection.send_error(msg["id"], "not_loaded", "House Sitter is not running")
        return

    @callback
    def send() -> None:
        if engine := _engine(hass):
            connection.send_message(
                websocket_api.event_message(
                    msg["id"],
                    {
                        "settings": engine.settings,
                        "active": engine.active,
                        "since": engine.since,
                        "away_since": engine.away_since,
                        "auto_held": engine.auto_held,
                        "plan": engine.plan(),
                        "log": list(engine.log),
                    },
                )
            )

    connection.subscriptions[msg["id"]] = async_dispatcher_connect(
        hass, SIGNAL_UPDATE, send
    )
    connection.send_result(msg["id"])
    send()


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "house_sitter/save", vol.Required("settings"): dict}
)
@websocket_api.async_response
async def ws_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save the settings from the page."""
    engine = _engine(hass)
    if engine is None:
        connection.send_error(msg["id"], "not_loaded", "House Sitter is not running")
        return
    try:
        await engine.async_set_settings(msg["settings"])
    except vol.Invalid as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "house_sitter/try", vol.Required("remote"): str}
)
@callback
def ws_try(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Open the next thing on a TV now."""
    engine = _engine(hass)
    thing = engine.try_tv(msg["remote"]) if engine else None
    if thing is None:
        connection.send_error(msg["id"], "not_found", "Save this TV first")
        return
    connection.send_result(msg["id"], {"thing": thing})
