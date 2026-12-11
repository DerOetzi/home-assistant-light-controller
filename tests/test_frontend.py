"""The card is registered once, under a URL that changes with its content."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.light_controller import frontend

from .helpers import setup_hub


async def test_card_url_carries_hash(hass: HomeAssistant) -> None:
    await setup_hub(hass)
    version = frontend.frontend_hash()
    urls = hass.data["frontend_extra_module_url"].urls
    assert frontend.card_url(version) in urls
    assert len(version) == 12
