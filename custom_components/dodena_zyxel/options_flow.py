"""Options are separate from SSH credentials."""
import voluptuous as vol
from homeassistant.config_entries import OptionsFlowWithReload
from .settings import AP_FIELDS,CENTRAL_FIELDS,CENTRAL_FLAGS,values

class Options(OptionsFlowWithReload):
    async def async_step_init(self,user_input=None):
        fields=CENTRAL_FIELDS if self.config_entry.data.get('central') else AP_FIELDS
        errors={}
        if user_input is not None:
            from .dns_resolver import local_ip
            if fields is CENTRAL_FIELDS and user_input.get('dns_server') and not local_ip(user_input['dns_server']):
                errors['dns_server']='invalid_dns_server'
            else:
                return self.async_create_entry(title='',data=values(user_input,fields))
        current=values(self.config_entry.options,fields)
        fields_schema={vol.Required(k,default=current[k]):vol.All(vol.Coerce(int),vol.Range(min=lo,max=hi)) for k,(_,lo,hi) in fields.items()}
        if fields is CENTRAL_FIELDS:
            fields_schema.update({vol.Required(k,default=current[k]):bool for k in CENTRAL_FLAGS})
            fields_schema[vol.Optional("dns_server",default=current["dns_server"])]=str
        schema=vol.Schema(fields_schema)
        return self.async_show_form(step_id='init',data_schema=schema,errors=errors)
