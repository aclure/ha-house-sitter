"""Finds the cameras in Home Assistant and the sensors that belong to them."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

PERSON = re.compile(r"person|human|people")
# Streams that are not the best one of a camera.
POOR = re.compile(r"low|medium|sub|insecure|package")


def camera_key(hass: HomeAssistant, camera: str) -> str:
    """The same for every stream of one camera."""
    entry = er.async_get(hass).async_get(camera)
    return entry.device_id if entry and entry.device_id else camera


def _sensors(hass: HomeAssistant, device_id: str) -> list[str]:
    """Person detection if the camera has that, otherwise motion."""
    entries = [
        entry
        for entry in er.async_entries_for_device(er.async_get(hass), device_id)
        if entry.domain == "binary_sensor" and not entry.hidden
    ]
    person = [e.entity_id for e in entries if PERSON.search(e.entity_id)]
    states = [hass.states.get(entity_id) for entity_id in person]
    if any(state is None or state.state != STATE_UNAVAILABLE for state in states):
        return person
    # Person detection that is off in the camera's own app stays unavailable.
    return person + [
        e.entity_id
        for e in entries
        if (e.device_class or e.original_device_class) in ("motion", "occupancy")
    ]


def all_cameras(
    hass: HomeAssistant, listed: list[dict[str, Any]], leave_out: list[str]
) -> list[dict[str, Any]]:
    """The cameras on the list, and every other camera with its own sensors."""
    skip = {camera_key(hass, camera) for camera in leave_out}
    items = [item for item in listed if camera_key(hass, item["camera"]) not in skip]
    skip |= {camera_key(hass, item["camera"]) for item in listed}
    registry = er.async_get(hass)
    entries = [
        entry
        for entry in registry.entities.values()
        if entry.domain == "camera"
        and entry.device_id
        and not entry.disabled
        and not entry.hidden
    ]
    entries.sort(key=lambda e: (bool(POOR.search(e.entity_id)), e.entity_id))
    for entry in entries:
        if entry.device_id in skip:
            continue
        skip.add(entry.device_id)
        if sensors := _sensors(hass, entry.device_id):
            items.append(
                {"camera": entry.entity_id, "sensors": sensors, "note": ""}
            )
    return items
