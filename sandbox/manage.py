#!/usr/bin/env python
"""Django's command-line utility for the sandbox, e.g. ``uv run python sandbox/manage.py shell``."""

import os
import sys
from pathlib import Path


def main() -> None:
    """Run a management command with the sandbox's settings."""
    # Python puts sandbox/ on the path, not the repository root, which holds the package ``sandbox``.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sandbox.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
