ARIA_CHANNEL = "unified"
ARIA_NAME = "ARIA"
ARIA_VERSION = "6.0.0"


def get_version():
    return ARIA_VERSION


def version_tuple():
    return (6, 0, 0)


__all__ = ["ARIA_CHANNEL", "ARIA_NAME", "ARIA_VERSION", "get_version", "version_tuple"]
