# Timezone KRunner Runner

KRunner D-Bus runner that shows your local time plus times for configured time zones.

## Requirements

- KDE Plasma 6 / KRunner
- Python 3 with D-Bus + GObject Introspection modules (dbus, gi)

## Install dependencies

### Arch Linux

```bash
sudo pacman -S --needed python python-dbus python-gobject tzdata
```

### Debian

```bash
sudo apt install python3 python3-dbus python3-gi tzdata
```

### Ubuntu

```bash
sudo apt install python3 python3-dbus python3-gi tzdata
```

## Install

```bash
./install.sh
```

Restart KRunner after install (the script prints the right command for your system).

## Usage

Type the trigger word (default: `timezone`) in KRunner:

- `timezone`

Results show the current date/time in 24-hour format for your local zone and
any configured zones.

## Configure time zones

Edit `~/.config/krunner-timezone.ini`:

```ini
[timezone]
keyword = timezone
zones = UTC, Europe/London, America/New_York
```

Zones can be comma or space separated.

Zones use the IANA naming scheme (`Region/City`). Examples:

- United States: `America/New_York`, `America/Chicago`, `America/Denver`, `America/Los_Angeles`
- United Kingdom: `Europe/London`
- Germany: `Europe/Berlin`
- Japan: `Asia/Tokyo`

You can also configure time zones in KRunner settings via the Configure button
(install the KCM in `./kcm` by running `./kcm/install.sh`).

Override via environment:

```bash
KRUNNER_TIMEZONE_KEYWORD=tz
KRUNNER_TIMEZONE_ZONES="UTC Europe/London"
```

## Troubleshooting

- If the runner does not appear, restart KRunner and ensure the runner is enabled.
- If you see import errors for dbus/gi, install Python D-Bus and GObject packages
  (often `python3-dbus` and `python3-gi` / `pygobject`).
- If the runner reports ZoneInfo is unavailable, install `tzdata`.
- If clipboard actions do not copy, install `wl-clipboard` (Wayland) or `xclip`/`xsel` (X11).

## Uninstall

```bash
./uninstall.sh
```
