"""Configure a single existing collector by its stable topic ID."""
import re
import voluptuous as vol
from homeassistant import config_entries
from .const import DOMAIN, CONF_COLLECTOR_ID

class LinuxFirewallMonitorConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            ident = user_input[CONF_COLLECTOR_ID].strip().lower()
            label = user_input['name'].strip()
            if not re.fullmatch(r'[0-9a-f]{20}', ident):
                errors[CONF_COLLECTOR_ID] = 'invalid_id'
            elif not label:
                errors['name'] = 'invalid_name'
            else:
                await self.async_set_unique_id(ident)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=label, data={CONF_COLLECTOR_ID: ident, 'name': label})
        return self.async_show_form(step_id='user', data_schema=vol.Schema({
            vol.Required('name'): str, vol.Required(CONF_COLLECTOR_ID): str,
        }), errors=errors)
