#!/bin/sh
set -eu

# Install the private configuration supplied via Railway secrets.
# Refuse startup if authentication or network settings are missing/unsafe.
python3 deploy/railway_config.py

# This process exposes an authenticated API for limited private testing.
# Video render requests are disabled unless the operator explicitly sets
# PLUTEVIRAL_RENDERING_ENABLED=true in Railway.
export PLUTEVIRAL_PRIVATE_RENDER_GATE=1
exec python3 main.py
