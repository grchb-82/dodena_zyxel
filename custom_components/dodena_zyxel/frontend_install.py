"""Deploy only the bundled dashboard assets to the existing /local path."""
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

_LOGGER = logging.getLogger(__name__)
ASSETS = (
    'client-controls.js', 'client-history.js', 'client-traffic.js',
    'dodena-zyxel-ap-card.js', 'dodena-zyxel-network-card.js',
    'icon.png', 'network-data.js', 'wifi-quality.js',
)


def install_frontend(config_dir: Path) -> None:
    source = Path(__file__).parent / 'frontend'
    target = config_dir / 'www' / 'dodena_zyxel'
    # Read all bundled assets before modifying the installed files.
    assets = {name: (source / name).read_bytes() for name in ASSETS}
    target.mkdir(parents=True, exist_ok=True)
    for name, content in assets.items():
        destination = target / name
        if destination.is_file() and destination.read_bytes() == content:
            continue
        temporary = None
        try:
            with NamedTemporaryFile(dir=target, delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(content)
            temporary.chmod(0o644)
            os.replace(temporary, destination)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


async def async_install_frontend(hass) -> None:
    try:
        await hass.async_add_executor_job(install_frontend, Path(hass.config.config_dir))
    except OSError:
        _LOGGER.exception('Dashboard assets could not be installed; monitoring remains available')
