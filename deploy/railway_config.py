"""Fail-closed Railway environment configuration for the private PluteViral renderer.

The encoded TOML is provided by the service operator in a secret variable.
No secret values or full configuration are logged.
"""
import base64
import binascii
import os
import pathlib
import tomllib


class DeploymentConfigurationError(ValueError):
    """Refuse startup when deployment configuration is absent or unsafe."""


def parse_private_config(encoded: str, allowed_origins: str = "") -> bytes:
    if not encoded:
        raise DeploymentConfigurationError("Missing PLUTEVIRAL_MPT_CONFIG_B64")
    if len(encoded) > 500_000:
        raise DeploymentConfigurationError("Configuration exceeds maximum size")
    try:
        raw = base64.b64decode(encoded, validate=True)
        settings = tomllib.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeError, binascii.Error, TypeError) as exc:
        raise DeploymentConfigurationError("Configuration is not valid base64 TOML") from exc

    api_key = settings.get("app", {}).get("api_key")
    if not isinstance(api_key, str) or len(api_key) < 32:
        raise DeploymentConfigurationError(
            "Configure an API key with at least 32 random characters"
        )
    if settings.get("listen_host") != "0.0.0.0" or settings.get("listen_port") != 8080:
        raise DeploymentConfigurationError("Private renderer must bind to 0.0.0.0:8080")
    if "*" in {item.strip() for item in allowed_origins.split(",")}:
        raise DeploymentConfigurationError("Wildcard browser origins are prohibited")
    return raw


def install_private_config(
    encoded: str,
    destination: pathlib.Path,
    allowed_origins: str = "",
) -> None:
    raw = parse_private_config(encoded, allowed_origins)
    destination.write_bytes(raw)
    destination.chmod(0o600)


if __name__ == "__main__":
    try:
        install_private_config(
            os.environ.get("PLUTEVIRAL_MPT_CONFIG_B64", ""),
            pathlib.Path("/MoneyPrinterTurbo/config.toml"),
            os.environ.get("CORS_ALLOWED_ORIGINS", ""),
        )
    except (DeploymentConfigurationError, OSError) as exc:
        raise SystemExit("Private renderer startup refused: " + str(exc))
    print("PluteViral: authenticated private configuration validated")
