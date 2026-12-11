"""Loads the Space-Track password without it going through the CLI configuration."""

import logging
import os


logger = logging.getLogger(__name__)


def load_space_track_password(path: str | None, env: str | None) -> str:
    """Loads the Space-Track password from a secret file or an environment variable.

    The file is tried first (intended for production, where an init container writes the secret
    to a mounted volume). The environment variable is the fallback, if the file is not given or
    does not exist.

    The CLI only receives the path and the name of the variable, never the password itself,
    because it logs its whole configuration at startup.

    Args:
        path:
            Path to a file with the password.

        env:
            Name of the environment variable with the password.

    Returns:
        The password, without surrounding whitespace.

    Raises:
        ValueError: If the file is empty, if the variable is not set or empty,
            or if neither source is given.
    """
    if path is not None and os.path.exists(path):
        logger.info(f"Reading the Space-Track password from the file '{path}'...")
        with open(path) as f:
            password = f.read().strip()

        if not password:
            raise ValueError(
                f"The secret file '{path}' exists but is empty. "
                "Check that the secret was fetched correctly."
            )

        return password

    if env is not None:
        logger.info(f"Reading the Space-Track password from the variable '{env}'...")
        password = os.environ.get(env, "").strip()

        if not password:
            raise ValueError(f"The environment variable '{env}' is not set or is empty.")

        return password

    raise ValueError(
        "No source for the Space-Track password: "
        "pass --space-track-password-path or --space-track-password-env."
    )
