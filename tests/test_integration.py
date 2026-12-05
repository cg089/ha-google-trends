"""Tests running the integration inside Home Assistant."""

from datetime import timedelta
from pathlib import Path
import re

import yaml
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.google_trending.api import FEED_URL
from custom_components.google_trending.const import DOMAIN
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.template import Template
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from .conftest import FEED, make_feed

README = (Path(__file__).parent.parent / "README.md").read_text()


def serve(aioclient_mock, body=FEED, status=200) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(FEED_URL, content=body, status=status)


def entity_id(hass, platform: str, key: str, geo: str = "DE") -> str | None:
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{geo}_{key}")


async def setup(hass, options=None) -> MockConfigEntry:
    await hass.config.async_update(language="de")
    entry = MockConfigEntry(
        domain=DOMAIN, title="Deutschland", unique_id="DE",
        data={"geo": "DE"}, options=options or {},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def render_readme_card(hass) -> list[str]:
    card = yaml.safe_load(re.search(r"```yaml\n(type: markdown.*?)```", README, re.S)[1])
    rendered = Template(card["content"], hass).async_render()
    return [line for line in rendered.splitlines() if line.strip()]


async def tick(hass, minutes=31) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_config_flow(hass, aioclient_mock) -> None:
    hass.config.country = "DE"
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM

    serve(aioclient_mock, status=400)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"geo": "zz"})
    assert result["errors"] == {"geo": "invalid_region"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"geo": "x/y"})
    assert result["errors"] == {"geo": "invalid_region"}
    serve(aioclient_mock, status=429)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"geo": "DE-BY"})
    assert result["errors"] == {"base": "rate_limited"}

    serve(aioclient_mock)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"geo": " de-by "})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Deutschland – Bayern"
    assert result["data"] == {"geo": "DE-BY"}
    await hass.async_block_till_done()

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"geo": "DE-BY"})
    assert result["reason"] == "already_configured"


async def test_entities(hass, aioclient_mock) -> None:
    serve(aioclient_mock)
    entry = await setup(hass)
    assert entry.state is ConfigEntryState.LOADED

    top = hass.states.get(entity_id(hass, "sensor", "top_search"))
    assert top.entity_id == "sensor.google_trends_deutschland_top_suchbegriff"
    assert top.state == "beispielbegriff eins"
    assert top.attributes["count"] == 2
    assert top.attributes["trends"][1]["traffic_min"] == 100
    assert entity_id(hass, "sensor", "rank_1") == "sensor.google_trends_deutschland_platz_1"
    assert hass.states.get(entity_id(hass, "sensor", "rank_2")).state == "beispielbegriff zwei"
    assert hass.states.get(entity_id(hass, "sensor", "rank_10")).state == "unknown"
    event = hass.states.get(entity_id(hass, "event", "new_trend"))
    assert event.entity_id == "event.google_trends_deutschland_neuer_trend"
    assert event.state == "unknown"
    assert entity_id(hass, "binary_sensor", "keyword_match") is None

    assert render_readme_card(hass) == [
        "1. **beispielbegriff eins** · 2000+ – [Beispielblatt](https://example.com/a)",
        "2. **beispielbegriff zwei** · 100+",
    ]

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_readme_card_sorts_by_traffic(hass, aioclient_mock) -> None:
    items = "".join(
        f"<item><title>{title}</title>{traffic}</item>"
        for title, traffic in (
            ("ohne", ""),
            ("klein", "<ht:approx_traffic>100+</ht:approx_traffic>"),
            ("gross", "<ht:approx_traffic>5000+</ht:approx_traffic>"),
            ("auch klein", "<ht:approx_traffic>100+</ht:approx_traffic>"),
        )
    )
    feed = (
        '<rss xmlns:ht="https://trends.google.com/trending/rss" version="2.0">'
        f"<channel>{items}</channel></rss>"
    )
    serve(aioclient_mock, body=feed.encode())
    entry = await setup(hass)

    assert [line.split(" ·")[0] for line in render_readme_card(hass)] == [
        "1. **gross**",
        "2. **klein**",
        "3. **auch klein**",
        "4. **ohne**",
    ]

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_new_trend_events_and_readme_automation(hass, aioclient_mock) -> None:
    serve(aioclient_mock, make_feed("alpha", "beta"))
    entry = await setup(hass)
    automation = yaml.safe_load(
        re.search(r"```yaml\n(alias: Neuer Suchtrend.*?)```", README, re.S)[1]
    )
    automation["conditions"][0]["value_template"] = (
        "{{ (trigger.to_state.attributes.traffic_min or 0) >= 100 }}"
    )
    assert await async_setup_component(hass, "persistent_notification", {})
    assert await async_setup_component(hass, "notify", {})
    assert await async_setup_component(hass, "automation", {"automation": [automation]})
    await hass.async_block_till_done()
    calls = async_capture_events(hass, "call_service")
    changes = async_capture_events(hass, EVENT_STATE_CHANGED)
    event_id = entity_id(hass, "event", "new_trend")

    def fired() -> list[str]:
        return [
            e.data["new_state"].attributes["title"]
            for e in changes
            if e.data["entity_id"] == event_id
        ]

    serve(aioclient_mock, make_feed("gamma", "alpha", "delta"))
    await tick(hass)
    assert fired() == ["gamma", "delta"]
    messages = [
        c.data["service_data"]["message"] for c in calls if c.data["domain"] == "notify"
    ]
    assert messages == ["gamma (500+)", "delta (500+)"]

    # A failed fetch must neither fire again nor disable the event entity.
    changes.clear()
    serve(aioclient_mock, status=500)
    await tick(hass, 62)
    assert fired() == []
    assert hass.states.get(entity_id(hass, "sensor", "top_search")).state == "unavailable"
    assert hass.states.get(event_id).state != "unavailable"

    # "beta" was gone only briefly.
    serve(aioclient_mock, make_feed("beta", "gamma"))
    await tick(hass, 93)
    assert fired() == []

    # A reload remembers the terms but reports ones that appeared meanwhile.
    serve(aioclient_mock, make_feed("beta", "epsilon"))
    changes.clear()
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    titles = [t for t in (
        e.data["new_state"].attributes.get("title")
        for e in changes
        if e.data["entity_id"] == event_id and e.data["new_state"]
    ) if t]
    assert titles[-1] == "epsilon"
    assert "beta" not in titles


async def test_long_absence_starts_quietly(hass, aioclient_mock, hass_storage) -> None:
    old = (dt_util.utcnow() - timedelta(days=3)).isoformat()
    entry = MockConfigEntry(domain=DOMAIN, unique_id="DE", data={"geo": "DE"})
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1, "key": f"{DOMAIN}.{entry.entry_id}", "data": {"seen": {"alt": old}},
    }
    serve(aioclient_mock)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id(hass, "event", "new_trend")).state == "unknown"
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert f"{DOMAIN}.{entry.entry_id}" not in hass_storage


async def test_setup_retries(hass, aioclient_mock) -> None:
    serve(aioclient_mock, status=500)
    entry = await setup(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_empty_feed(hass, aioclient_mock) -> None:
    serve(aioclient_mock, make_feed())
    await setup(hass)
    assert hass.states.get(entity_id(hass, "sensor", "top_search")).state == "unknown"


async def test_options_add_and_remove_keywords(hass, aioclient_mock) -> None:
    serve(aioclient_mock)
    entry = await setup(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 60, "keywords": ["köln", " "]}
    )
    await hass.async_block_till_done()
    assert entry.options == {"scan_interval": 60, "keywords": ["köln"]}
    assert entry.runtime_data.update_interval == timedelta(minutes=60)
    state = hass.states.get(entity_id(hass, "binary_sensor", "keyword_match"))
    assert state.entity_id == "binary_sensor.google_trends_deutschland_stichwort_treffer"
    assert state.state == "on"
    assert state.attributes["matching_titles"] == ["beispielbegriff eins"]

    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 60, "keywords": []}
    )
    await hass.async_block_till_done()
    assert entity_id(hass, "binary_sensor", "keyword_match") is None
