"""One derived summary per collector; existing MQTT entities stay intact."""
from homeassistant.components import mqtt
from homeassistant.components.sensor import SensorEntity
from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later
from .assessment import assess
from .const import CONF_COLLECTOR_ID, DOMAIN, EXPIRY

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([SecuritySummary(entry)])

class SecuritySummary(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_name = 'Security summary'
    _attr_icon = 'mdi:shield-search'
    _attr_available = False
    _attr_native_value = None

    def __init__(self, entry):
        self._ident = entry.data[CONF_COLLECTOR_ID]
        self._attr_unique_id = self._ident + '_security_summary'
        self._attr_device_info = {'identifiers': {(DOMAIN, self._ident)}, 'name': entry.data['name'], 'manufacturer': 'Linux Firewall Monitor'}
        self._attr_extra_state_attributes = {'findings': []}
        self._cancel_expiry = None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(await mqtt.async_subscribe(self.hass, f'linux_firewall_monitor/{self._ident}/state', self._receive, qos=1))
        self.async_on_remove(self._cancel_timeout)

    @callback
    def _cancel_timeout(self):
        if self._cancel_expiry is not None:
            self._cancel_expiry()
            self._cancel_expiry = None

    @callback
    def _receive(self, message):
        if message.retain:
            return
        self._cancel_timeout()
        status, findings = assess(message.payload)
        self._attr_native_value = status
        self._attr_extra_state_attributes = {'findings': findings}
        self._attr_available = True
        self._cancel_expiry = async_call_later(self.hass, EXPIRY, self._expire)
        self.async_write_ha_state()

    @callback
    def _expire(self, _now):
        self._cancel_expiry = None
        self._attr_available = False
        self._attr_native_value = None
        self._attr_extra_state_attributes = {'findings': []}
        self.async_write_ha_state()
