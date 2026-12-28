"""Exercise the sensor lifecycle with isolated HA/MQTT test doubles."""
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).parent / "custom_components/linux_firewall_monitor"


class SensorDouble:
    async def async_added_to_hass(self):
        pass

    def async_on_remove(self, callback):
        self.callbacks.append(callback)

    def async_write_ha_state(self):
        self.writes += 1


def load_sensor():
    package = "_lfm_lifecycle"
    modules = {}
    for name in (
        "homeassistant", "homeassistant.components",
        "homeassistant.components.mqtt", "homeassistant.components.sensor",
        "homeassistant.core", "homeassistant.helpers", "homeassistant.helpers.event",
        package,
    ):
        modules[name] = types.ModuleType(name)
    modules[package].__path__ = [str(ROOT)]
    mqtt = modules["homeassistant.components.mqtt"]
    mqtt.async_subscribe = AsyncMock(return_value=Mock())
    modules["homeassistant.components"].mqtt = mqtt
    modules["homeassistant.components.sensor"].SensorEntity = SensorDouble
    modules["homeassistant.core"].callback = lambda fn: fn
    schedule = Mock(side_effect=lambda *args: Mock())
    modules["homeassistant.helpers.event"].async_call_later = schedule
    name = package + ".sensor"
    spec = importlib.util.spec_from_file_location(name, ROOT / "sensor.py")
    sensor = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(sensor)
    return sensor, mqtt, schedule


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_subscription_expiry_recovery_and_cleanup(self):
        sensor, mqtt, schedule = load_sensor()
        ident = "1234567890abcdef1234"
        item = sensor.SecuritySummary(
            types.SimpleNamespace(data={"collector_id": ident, "name": "Test"})
        )
        item.hass = object()
        item.callbacks = []
        item.writes = 0
        await item.async_added_to_hass()
        mqtt.async_subscribe.assert_awaited_once_with(
            item.hass, f"linux_firewall_monitor/{ident}/state", item._receive, qos=1
        )
        message = types.SimpleNamespace(payload=json.dumps({"collection_complete": False}), retain=True)
        item._receive(message)
        self.assertFalse(item._attr_available)
        schedule.assert_not_called()
        message.retain = False
        item._receive(message)
        self.assertTrue(item._attr_available)
        self.assertEqual(item._attr_native_value, "unknown")
        self.assertEqual(schedule.call_args.args[1], 300)
        schedule.call_args.args[2](None)
        self.assertFalse(item._attr_available)
        self.assertIsNone(item._attr_native_value)
        item._receive(message)
        self.assertTrue(item._attr_available)
        cancel = item._cancel_expiry
        for callback in item.callbacks:
            callback()
        cancel.assert_called_once()
        mqtt.async_subscribe.return_value.assert_called_once()
