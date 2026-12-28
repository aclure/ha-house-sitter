"""The House Sitter switch, for dashboards and automations."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .engine import SIGNAL_UPDATE, HouseSitterEngine

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[HouseSitterEngine],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the switch."""
    async_add_entities([HouseSitterSwitch(entry.runtime_data, entry.entry_id)])


class HouseSitterSwitch(SwitchEntity):
    """Turns House Sitter on and off."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_translation_key = "house_sitter"

    def __init__(self, engine: HouseSitterEngine, entry_id: str) -> None:
        """Keep the engine."""
        self._engine = engine
        self._attr_unique_id = entry_id
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, entry_id)},
            name="House Sitter",
        )

    async def async_added_to_hass(self) -> None:
        """Follow changes made on the page."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_UPDATE, self.async_write_ha_state
            )
        )

    @property
    def is_on(self) -> bool:
        """Return whether House Sitter is on."""
        return self._engine.active

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn on."""
        await self._engine.async_set_active(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn off."""
        await self._engine.async_set_active(False)
