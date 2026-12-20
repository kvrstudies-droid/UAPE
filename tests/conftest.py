"""Shared pytest configuration (MVP 01: NiceGUI user-interaction fixtures).

The NiceGUI test plugin is loaded only when nicegui is installed (studio
tooling). CI installs the wheel-base extras only, so the plugin list is
empty there and the studio app tests skip via importorskip.
"""
import importlib.util

pytest_plugins = ["nicegui.testing.user_plugin"] if importlib.util.find_spec("nicegui") else []
