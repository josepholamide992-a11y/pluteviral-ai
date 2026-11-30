"""Security tests for the Railway private-renderer startup configuration."""
import base64
from pathlib import Path

import pytest

from deploy.railway_config import (
    DeploymentConfigurationError,
    install_private_config,
    parse_private_config,
)


def _encoded(key="X" * 40, host="0.0.0.0", port=8080):
    payload = f'listen_host = "{host}"\nlisten_port = {port}\n[app]\napi_key = "{key}"\n'
    return base64.b64encode(payload.encode("utf-8")).decode("ascii")


def test_startup_rejects_missing_corrupted_and_short_keys():
    for value in ("", "not valid b64 ***", _encoded(key="short")):
        with pytest.raises(DeploymentConfigurationError):
            parse_private_config(value)


def test_startup_rejects_insecure_listeners_and_wildcard_origins():
    for value in (_encoded(host="127.0.0.1"), _encoded(port=8501)):
        with pytest.raises(DeploymentConfigurationError):
            parse_private_config(value)
    with pytest.raises(DeploymentConfigurationError, match="Wildcard"):
        parse_private_config(_encoded(), "https://preview.example, * ")


def test_startup_writes_protected_toml(tmp_path: Path):
    config_path = tmp_path / "config.toml"
    encoded = _encoded()
    install_private_config(encoded, config_path, "https://preview.example")
    assert config_path.read_bytes() == base64.b64decode(encoded)
    assert config_path.stat().st_mode & 0o777 == 0o600


def test_startup_rejects_invalid_toml_and_large_config():
    malformed = base64.b64encode(b"[app\napi_key=not-toml").decode("ascii")
    with pytest.raises(DeploymentConfigurationError):
        parse_private_config(malformed)
    with pytest.raises(DeploymentConfigurationError, match="size"):
        parse_private_config("A" * 500_004)
