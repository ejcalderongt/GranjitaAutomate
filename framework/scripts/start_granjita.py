"""Start the local lab dashboard and recover configured Android transports."""
import logging
from pathlib import Path

import uvicorn

from core.device_health import DeviceHealth
from core.project_env import load_project_environment
from ui.lab_api import create_app

ROOT = Path(__file__).resolve().parents[1]


def main():
    log_dir = ROOT / 'runs'
    log_dir.mkdir(exist_ok=True)
    logging.basicConfig(filename=log_dir / 'granjita_startup.log', level=logging.INFO,
                        format='%(asctime)s %(levelname)s %(message)s')
    load_project_environment()
    uvicorn.run(create_app(device_health=DeviceHealth(ROOT)), host='127.0.0.1', port=8765, access_log=False,
                log_config=None)


if __name__ == '__main__':
    main()
