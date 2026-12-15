import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class Config:
    archive_file: str
    departments_file: str
    reports_file: str


class ConfigError(Exception):
    pass


def load_config(path: str | Path) -> Config:
    """Load and validate application configuration."""
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)

    except FileNotFoundError as e:
        raise ConfigError(f"{path}: file not found") from e

    except json.JSONDecodeError as e:
        raise ConfigError(f"{path}: invalid JSON") from e

    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a JSON object")

    try:
        return Config(
            archive_file=data["archive_file"],
            departments_file=data["departments_file"],
            reports_file=data["reports_file"],
        )

    except KeyError as e:
        raise ConfigError(f"{path}: missing key {e}") from e



class ReportStorage(Protocol):
    def load(self) -> list[dict[str, Any]]:
        ...

    def save(self, records: list[dict[str, Any]]) -> None:
        ...

class JsonReportStorage:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> list[dict[str, Any]]:
        """Load saved reports from a JSON file."""
        try:
            with self.path.open(encoding="utf-8") as file:
                records = json.load(file)

        except FileNotFoundError:
            return []

        except json.JSONDecodeError:
            print(
                f"Warning: {self.path} contains invalid JSON",
                file=sys.stderr,
            )
            return []

        if not isinstance(records, list):
            print(
                f"Warning: {self.path} must contain a list",
                file=sys.stderr,
            )
            return []

        return records

    def save(self, records: list[dict[str, Any]]) -> None:
        """Save reports to a JSON file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)

        with self.path.open("w", encoding="utf-8") as file:
            json.dump(records, file, indent=2)

class MemoryReportStorage:
    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def load(self) -> list[dict[str, Any]]:
        return [record.copy() for record in self.records]

    def save(self, records: list[dict[str, Any]]) -> None:
        self.records = [record.copy() for record in records]