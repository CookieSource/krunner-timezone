#!/usr/bin/env python3
"""KRunner DBus runner that shows time in configured time zones."""

from __future__ import annotations

import configparser
from datetime import datetime, timezone, timedelta
import os
import re
import shutil
import subprocess
from typing import Dict, List, Optional, Tuple

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop

try:
    from gi.repository import GLib
except Exception:  # pragma: no cover
    import gobject as GLib

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover
    ZoneInfo = None

DBUS_INTERFACE = "org.kde.krunner1"
SERVICE_NAME = os.environ.get("KRUNNER_TIMEZONE_SERVICE", "org.kde.krunner.timezone")
OBJECT_PATH = os.environ.get("KRUNNER_TIMEZONE_PATH", "/TimezoneRunner")
CONFIG_PATH = os.path.expanduser("~/.config/krunner-timezone.ini")
DEFAULT_KEYWORD = "timezone"
DEFAULT_ZONES = ["UTC"]
RUNNER_ID = "timezone"
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


class TimezoneRunner(dbus.service.Object):
    def __init__(self, bus: dbus.Bus, object_path: str) -> None:
        super().__init__(bus, object_path)
        self._last_values: Dict[str, str] = {}
        self.keywords = self._load_keywords()
        self.primary_keyword = self.keywords[0] if self.keywords else DEFAULT_KEYWORD
        self.zones = self._load_zones()

    def _load_keywords(self) -> List[str]:
        env_keyword = os.environ.get("KRUNNER_TIMEZONE_KEYWORD")
        if env_keyword:
            return self._split_keywords(env_keyword)

        krunner_keywords = self._read_krunner_trigger_words()
        if krunner_keywords:
            return krunner_keywords

        config = configparser.ConfigParser()
        if os.path.exists(CONFIG_PATH):
            config.read(CONFIG_PATH)
            if config.has_option("timezone", "keyword"):
                return self._split_keywords(config.get("timezone", "keyword"))

        return [DEFAULT_KEYWORD]

    def _load_zones(self) -> List[str]:
        env_zones = os.environ.get("KRUNNER_TIMEZONE_ZONES")
        if env_zones:
            zones = self._split_zones(env_zones)
            if zones:
                return zones

        config = configparser.ConfigParser()
        if os.path.exists(CONFIG_PATH):
            config.read(CONFIG_PATH)
            if config.has_option("timezone", "zones"):
                zones = self._split_zones(config.get("timezone", "zones"))
                if zones:
                    return zones

        return list(DEFAULT_ZONES)

    @staticmethod
    def _normalize_keyword(keyword: str) -> str:
        normalized = keyword.strip()
        if normalized.endswith(":"):
            normalized = normalized[:-1].strip()
        return normalized or DEFAULT_KEYWORD

    def _split_keywords(self, raw: str) -> List[str]:
        parts = re.split(r"[,;\t\s]+", raw.strip())
        keywords = []
        for part in parts:
            normalized = self._normalize_keyword(part)
            if normalized:
                keywords.append(normalized)
        return keywords or [DEFAULT_KEYWORD]

    @staticmethod
    def _split_zones(raw: str) -> List[str]:
        parts = re.split(r"[,;\t\s]+", raw.strip())
        zones: List[str] = []
        seen = set()
        for part in parts:
            cleaned = part.strip()
            if not cleaned or cleaned in seen:
                continue
            zones.append(cleaned)
            seen.add(cleaned)
        return zones

    def _read_krunner_trigger_words(self) -> List[str]:
        command = [
            "kreadconfig6",
            "--file",
            "krunnerrc",
            "--group",
            "Runners",
            "--group",
            RUNNER_ID,
        ]

        for key in ("TriggerWords", "triggerWords"):
            try:
                result = subprocess.run(
                    [*command, "--key", key],
                    capture_output=True,
                    text=True,
                    check=False,
                )
            except Exception:
                continue

            value = result.stdout.strip()
            if value:
                return self._split_keywords(value)

        return []

    def _match_prefix(self, query: str) -> Optional[str]:
        q = query.strip()
        if not q:
            return ""

        lowered = q.lower()
        matched_keyword = None
        for keyword in self.keywords:
            if lowered.startswith(keyword.lower()):
                matched_keyword = keyword
                break

        if matched_keyword is None:
            return q

        remainder = q[len(matched_keyword) :].strip()
        if remainder.startswith(":"):
            remainder = remainder[1:].strip()
        return remainder

    @staticmethod
    def _copy_to_clipboard(value: str) -> bool:
        if not value:
            return False

        try:
            bus = dbus.SessionBus()
            proxy = bus.get_object("org.kde.klipper", "/klipper")
            iface = dbus.Interface(proxy, "org.kde.klipper.klipper")
            iface.setClipboardContents(value)
            return True
        except Exception:
            pass

        commands = [
            ("wl-copy", []),
            ("xclip", ["-selection", "clipboard"]),
            ("xsel", ["--clipboard", "--input"]),
        ]

        for command, args in commands:
            if shutil.which(command):
                try:
                    subprocess.run([command, *args], input=value.encode("utf-8"), check=False)
                    return True
                except Exception:
                    continue

        return False

    @staticmethod
    def _format_offset(value: timedelta) -> str:
        total_minutes = int(value.total_seconds() // 60)
        sign = "+" if total_minutes >= 0 else "-"
        total_minutes = abs(total_minutes)
        hours, minutes = divmod(total_minutes, 60)
        return f"UTC{sign}{hours:02d}:{minutes:02d}"

    @staticmethod
    def _tz_label(dt: datetime, fallback: str) -> str:
        tzinfo = dt.tzinfo
        if tzinfo is None:
            return fallback
        key = getattr(tzinfo, "key", None)
        if key:
            return str(key)
        name = dt.tzname()
        if name:
            return str(name)
        return fallback

    @staticmethod
    def _zone_subtext(zone_name: str, dt: datetime, include_label: bool = True) -> str:
        tzname = dt.tzname() or ""
        offset = dt.utcoffset() or timedelta(0)
        offset_text = TimezoneRunner._format_offset(offset)
        parts: List[str] = []
        if include_label and zone_name:
            parts.append(zone_name)
        if tzname and tzname not in parts:
            parts.append(tzname)
        parts.append(offset_text)
        return " (" + ", ".join(parts) + ")"

    def _make_match(
        self,
        match_id: str,
        text: str,
        subtext: str,
        relevance: float,
        match_type: int,
        with_actions: bool = True,
    ) -> Tuple[str, str, str, int, float, dbus.Dictionary]:
        props: Dict[str, object] = {
            "subtext": subtext,
            "category": "Timezones",
        }

        if with_actions:
            props["actions"] = dbus.Array(["copy"], signature="s")

        return (
            match_id,
            text,
            "preferences-system-time",
            match_type,
            relevance,
            dbus.Dictionary(props, signature="sv"),
        )

    @dbus.service.method(DBUS_INTERFACE, out_signature="a(sss)")
    def Actions(self) -> List[Tuple[str, str, str]]:  # noqa: N802
        return [("copy", "Copy", "edit-copy")]

    @dbus.service.method(DBUS_INTERFACE, in_signature="", out_signature="a{sv}")
    def Config(self) -> dbus.Dictionary:  # noqa: N802
        self.keywords = self._load_keywords()
        self.primary_keyword = self.keywords[0] if self.keywords else DEFAULT_KEYWORD
        self.zones = self._load_zones()
        config = {
            "MinLetterCount": dbus.Int32(1),
            "TriggerWords": dbus.Array(self.keywords, signature="s"),
        }
        return dbus.Dictionary(config, signature="sv")

    @dbus.service.method(DBUS_INTERFACE, in_signature="ss")
    def Run(self, matchId: str, actionId: str) -> None:  # noqa: N802
        value = self._last_values.get(matchId)
        if not value:
            return
        self._copy_to_clipboard(value)

    @dbus.service.method(DBUS_INTERFACE)
    def Teardown(self) -> None:  # noqa: N802
        self._last_values.clear()

    @dbus.service.method(DBUS_INTERFACE, in_signature="s", out_signature="a(sssida{sv})")
    def Match(self, query: str):  # noqa: N802
        remainder = self._match_prefix(query)
        if remainder is None:
            return []

        self._last_values.clear()
        self.zones = self._load_zones()

        if ZoneInfo is None:
            return [
                self._make_match(
                    "error",
                    "ZoneInfo is not available",
                    "Install Python's zoneinfo module to use this runner",
                    relevance=0.3,
                    match_type=10,
                    with_actions=False,
                )
            ]

        search = remainder.strip().lower()
        matches: List[Tuple[str, str, str, int, float, dbus.Dictionary]] = []

        now_utc = datetime.now(timezone.utc)
        local_dt = now_utc.astimezone()
        local_label = self._tz_label(local_dt, "Local")

        if not search or search in "local" or search in local_label.lower():
            time_text = local_dt.strftime(TIME_FORMAT)
            match_id = "local"
            self._last_values[match_id] = time_text
            matches.append(
                self._make_match(
                    match_id,
                    f"Local: {time_text}",
                    f"Local time{self._zone_subtext(local_label, local_dt)}",
                    relevance=1.0,
                    match_type=100,
                )
            )

        zones = self.zones or []
        invalid_zones: List[str] = []
        for zone in zones:
            if search and search not in zone.lower():
                continue
            try:
                tz = ZoneInfo(zone)
            except Exception:
                invalid_zones.append(zone)
                continue
            dt = now_utc.astimezone(tz)
            time_text = dt.strftime(TIME_FORMAT)
            match_id = f"zone:{zone}"
            self._last_values[match_id] = time_text
            matches.append(
                self._make_match(
                    match_id,
                    f"{zone}: {time_text}",
                    f"{zone}{self._zone_subtext(zone, dt, include_label=False)}",
                    relevance=0.8,
                    match_type=100,
                )
            )

        for zone in invalid_zones:
            if search and search not in zone.lower():
                continue
            matches.append(
                self._make_match(
                    f"invalid:{zone}",
                    f"Unknown time zone: {zone}",
                    "Check spelling or use names like Europe/London",
                    relevance=0.2,
                    match_type=10,
                    with_actions=False,
                )
            )

        if not matches:
            if self.zones:
                message = "No matching time zones"
                detail = "Try a different filter or update your configured zones"
            else:
                message = "No time zones configured"
                detail = "Open Configure to add time zones"
            matches.append(
                self._make_match(
                    "empty",
                    message,
                    detail,
                    relevance=0.3,
                    match_type=10,
                    with_actions=False,
                )
            )

        return matches


def main() -> int:
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    dbus.service.BusName(SERVICE_NAME, bus)
    TimezoneRunner(bus, OBJECT_PATH)

    loop = GLib.MainLoop()
    loop.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
