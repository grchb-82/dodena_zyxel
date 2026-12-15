"""Read device entries through the current HA registry collection API."""


def device_entries(registry):
    collection = registry.devices
    # Plain dictionaries occur in older HA versions and test fixtures, not
    # in the current read-only DeviceEntry collection.
    return collection.values() if type(collection) is dict else collection


def pairs(values):
    """Ignore malformed registry identifiers without losing other devices."""
    for value in values or ():
        if (isinstance(value, (tuple, list)) and len(value) == 2
                and all(isinstance(item, str) for item in value)):
            yield value[0], value[1]
