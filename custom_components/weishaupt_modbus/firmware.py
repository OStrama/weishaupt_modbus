"""Match controller versions only within explicitly supported heat pump models."""

from dataclasses import dataclass
import re

type Version = tuple[int, int] | tuple[int, int, int]

_VERSION = re.compile(
    r"(?:WWP-CPU COM\s+)?V?([0-9]{1,3})\.([0-9]{1,3})"
    r"(?:\s*R(?:ev\.?)?\s*([0-9]{1,3}))?",
    re.IGNORECASE,
)


def parse_firmware(value: str | None) -> Version | None:
    """Keep a missing revision distinct from R0."""
    if not isinstance(value, str) or not (match := _VERSION.fullmatch(value.strip())):
        return None
    release = (int(match[1]), int(match[2]))
    return release if match[3] is None else (*release, int(match[3]))


def normalize_firmware(value: str | None) -> str:
    """Preserve unrecognised controller labels without guessing a revision."""
    if not isinstance(value, str):
        return ""
    cleaned = value.strip()
    if cleaned.lower() == "unknown":
        return "unknown"
    version = parse_firmware(cleaned)
    if version is None or len(version) == 2:
        return cleaned
    major, minor, revision = version
    return f"WWP-CPU COM V{major}.{minor} R{revision:02d}"


@dataclass(frozen=True, slots=True)
class FirmwareRule:
    """Inclusive numeric bounds. A two-part bound covers the entire release."""

    models: frozenset[str]
    minimum: Version | None = None
    maximum: Version | None = None

    def matches(self, model: str, firmware: str | None) -> bool:
        """Reject other models, unknown versions and ambiguous boundary revisions."""
        if model not in self.models:
            return False
        version = parse_firmware(firmware)
        if version is None:
            return False
        if self.minimum and version[: len(self.minimum)] < self.minimum:
            return False
        if self.maximum:
            if (
                len(version) == 2
                and len(self.maximum) == 3
                and version == self.maximum[:2]
            ):
                return False
            if version[: len(self.maximum)] > self.maximum:
                return False
        return True
