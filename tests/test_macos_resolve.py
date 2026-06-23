"""macOS app + location resolution (hermetic: fake the installed-app list)."""

from pathlib import Path

from platforms.macos import MacOSPlatform


class FakeMac(MacOSPlatform):
    """A MacOSPlatform whose 'installed' apps are fixed for testing."""

    _APPS = ["Notes", "Google Chrome", "Visual Studio Code", "Safari", "WhatsApp"]

    def installed_apps(self):  # type: ignore[override]
        return list(self._APPS)


def test_resolve_exact_case_insensitive():
    mac = FakeMac()
    assert mac.resolve_app("notes") == "Notes"
    assert mac.resolve_app("SAFARI") == "Safari"


def test_resolve_substring():
    mac = FakeMac()
    assert mac.resolve_app("chrome") == "Google Chrome"
    assert mac.resolve_app("code") == "Visual Studio Code"


def test_resolve_alias_wins():
    mac = FakeMac()
    assert mac.resolve_app("vs code", {"vs code": "Visual Studio Code"}) == "Visual Studio Code"


def test_resolve_fuzzy_for_mishearing():
    mac = FakeMac()
    assert mac.resolve_app("note") == "Notes"


def test_resolve_unknown_titlecases():
    mac = FakeMac()
    assert mac.resolve_app("photoshop") == "Photoshop"


def test_location_known_names():
    home = Path.home()
    assert MacOSPlatform._resolve_location("downloads") == home / "Downloads"
    assert MacOSPlatform._resolve_location("downloads folder") == home / "Downloads"
    assert MacOSPlatform._resolve_location("applications") == Path("/Applications")


def test_location_literal_path():
    assert MacOSPlatform._resolve_location("~/projects") == Path.home() / "projects"
