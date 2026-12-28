"""Set up Vacation Mode from the UI. All settings live on the Vacation Mode page."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class VacationModeConfigFlow(ConfigFlow, domain=DOMAIN):
    """One confirmation step, nothing to fill in."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for confirmation, then create the entry."""
        if user_input is not None:
            return self.async_create_entry(title="Vacation Mode", data={})
        return self.async_show_form(step_id="user")
