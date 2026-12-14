"""Run the package hook in a temporary filesystem under both install orders."""
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
# Legacy luci.mk fallback, as present in the reported r3 IPK.
LEGACY = """[ -n "$$$${IPKG_INSTROOT}" ] || {
    (. /etc/uci-defaults/50_luci-ddnsto) && rm -f /etc/uci-defaults/50_luci-ddnsto
    rm -f /tmp/luci-indexcache
    rm -rf /tmp/luci-modulecache/
    killall -HUP rpcd 2>/dev/null
    exit 0
}"""


class PostinstTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        (self.root / "rules.mk").touch()
        feed = self.root / "feeds/luci"
        feed.mkdir(parents=True)
        (feed / "luci.mk").write_text(
            "ifndef Package/luci-app-ddnsto/postinst\n"
            "define Package/luci-app-ddnsto/postinst\n" + LEGACY +
            "\nendef\nendif\n")
        hook = self.root / "hook"
        probe = ("include " + str(ROOT / "luci-app-ddnsto/Makefile") + "\n"
                 "$(file >" + str(hook) + ",$(value Package/luci-app-ddnsto/postinst))\n"
                 "probe:;@:\n")
        subprocess.run(["make", "--no-print-directory", "-f", "-",
                        "TOPDIR=" + str(self.root), "probe"], input=probe,
                       text=True, capture_output=True, check=True)
        # Decode the two levels of dollar escaping used by BuildPackage.
        script = hook.read_text().replace("$$$$", "$")
        script = script.replace("/etc/uci-defaults/", str(self.root) + "/")
        script = script.replace("/tmp/luci-", str(self.root) + "/luci-")
        script = script.replace("killall -HUP rpcd 2>/dev/null", ":")
        self.script = script
        self.defaults = self.root / "50_luci-ddnsto"
        source = ROOT / "luci-app-ddnsto/root/etc/uci-defaults/50_luci-ddnsto"
        self.defaults.write_text(source.read_text().replace(
            "/tmp/luci-", str(self.root) + "/luci-"))
        self.cache = self.root / "luci-indexcache"
        self.cache.write_text("stale")

    def run_hook(self, offline=False):
        env = dict(os.environ, IPKG_INSTROOT=str(self.root) if offline else "")
        result = subprocess.run(["/bin/sh", "-c", self.script], env=env,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")

    def test_legacy_hook_first(self):
        self.run_hook()
        self.assertFalse(self.defaults.exists())
        self.assertFalse(self.cache.exists())

    def test_kwrt_defaults_first(self):
        subprocess.run(["/bin/sh", str(self.defaults)], check=True)
        self.defaults.unlink()
        self.run_hook()
        self.assertFalse(self.cache.exists())

    def test_repeated_hook(self):
        self.run_hook()
        self.run_hook()

    def test_offline_install_defers_initialization(self):
        self.run_hook(offline=True)
        self.assertTrue(self.defaults.exists())
        self.assertTrue(self.cache.exists())

    def test_failed_defaults_preserved_for_retry(self):
        self.defaults.write_text("exit 1\n")
        self.run_hook()
        self.assertTrue(self.defaults.exists())


if __name__ == "__main__":
    unittest.main()
