import asyncssh
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.core import callback
from .const import DOMAIN,SLOW
from .ssh import SSH
from .parser import parse

class Flow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION=1
    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        from .options_flow import Options
        return Options()
    async def async_step_import(self, user_input):
        if not user_input.get('central'):
            return self.async_abort(reason='cannot_connect')
        await self.async_set_unique_id('network_overview')
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title='DODENA Zyxel – Zentrale',data={'central':True})

    async def async_step_user(self,user_input=None):
        errors={}
        if user_input:
            try:
                import asyncio
                key=await asyncio.wait_for(asyncssh.get_server_host_key(user_input['host'],user_input['port']),20)
                self.pending=dict(user_input,host_key=key.export_public_key().decode())
                self.fingerprint=key.get_fingerprint('sha256')
                return await self.async_step_confirm()
            except Exception: errors['base']='cannot_connect'
        return self.async_show_form(step_id='user',data_schema=vol.Schema({vol.Required('host'):str,vol.Required('port',default=22):vol.All(vol.Coerce(int),vol.Range(min=1,max=65535)),vol.Required('username',default='admin'):str,vol.Required('password'):TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),vol.Required('name',default='Zyxel AP'):str}),errors=errors)
    async def async_step_confirm(self,user_input=None):
        errors={}
        if user_input is not None:
            ssh=SSH(self.pending)
            try:
                data=parse(await ssh.run(SLOW[:2]))
                if not data.get('serial'): raise ValueError('No serial')
                await self.async_set_unique_id(data['serial'])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=self.pending['name'],data=self.pending)
            except AbortFlow: raise
            except asyncssh.PermissionDenied: errors['base']='invalid_auth'
            except Exception: errors['base']='cannot_connect'
            finally: await ssh.close()
        return self.async_show_form(step_id='confirm',description_placeholders={'fingerprint':self.fingerprint},data_schema=vol.Schema({}),errors=errors)

    async def async_step_reconfigure(self,user_input=None):
        entry=self._get_reconfigure_entry()
        if entry.data.get('central'):
            return self.async_abort(reason='central_reconfigure')
        errors={}
        if user_input is not None:
            # Never silently accept a changed host key or a different AP.
            pending={**entry.data,**{k:user_input[k] for k in ('host','port','username','password')}}
            ssh=SSH(pending)
            try:
                data=parse(await ssh.run(SLOW[:2]))
                if data.get('serial')!=entry.unique_id:
                    errors['base']='wrong_device'
            except asyncssh.PermissionDenied:
                errors['base']='invalid_auth'
            except Exception:
                errors['base']='cannot_connect'
            finally:
                await ssh.close()
            if not errors:
                return self.async_update_reload_and_abort(entry,data_updates=pending)
        schema=vol.Schema({
            vol.Required('host',default=entry.data['host']):str,
            vol.Required('port',default=entry.data['port']):vol.All(vol.Coerce(int),vol.Range(min=1,max=65535)),
            vol.Required('username',default=entry.data['username']):str,
            vol.Required('password'):TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        })
        return self.async_show_form(step_id='reconfigure',data_schema=schema,errors=errors)
