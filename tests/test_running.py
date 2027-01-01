"""The app runs without a window: it has to stop by itself, but never while it's needed."""
import os
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fmlib import app   # noqa: E402


class Running(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.game = False
        for p in (unittest.mock.patch.dict(os.environ, {"APPDATA": t.name}), unittest.mock.patch.object(app, "PORT", 0),
                  unittest.mock.patch.object(app, "game_running", lambda: self.game)):
            p.start()
            self.addCleanup(p.stop)
        self.state, self.presence = app.State(), app.Presence()
        self.presence.WAIT = 0.6
        self.looks = 0
        self.state.watch_once = self.look
        self.server = app.Server((app.HOST, 0), app.make_handler(self.state, self.presence))
        self.addCleanup(self.server.server_close)
        app.PORT = self.server.server_address[1]
        self.main = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        self.main.start()
        self.addCleanup(self.server.shutdown)
        threading.Thread(target=app._stop_loop, args=(self.server, self.state, self.presence, 0.05), daemon=True).start()

    def look(self):
        self.looks += 1

    def stopped(self, wait):
        self.main.join(wait)
        return not self.main.is_alive()

    def test_stays_until_a_page_was_closed(self):
        self.assertFalse(self.stopped(1.2))                          # no page yet
        app._call("/api/status")
        app._call("/api/bye", b"{}")
        self.assertTrue(self.stopped(3))
        self.assertEqual(self.looks, 1)                              # one last look for a new franchise

    def test_reload_or_another_page_keeps_it(self):
        app._call("/api/bye", b"{}")
        app._call("/api/status")
        self.assertFalse(self.stopped(1.2))

    def test_waits_for_the_game(self):
        self.game = True
        app._call("/api/bye", b"{}")
        self.assertFalse(self.stopped(1.2))
        self.game = False
        self.assertTrue(self.stopped(3))

    def test_never_stops_during_a_change(self):
        doing, done = threading.Event(), []
        def slow():
            doing.set()
            time.sleep(1.2)
            done.append(self.main.is_alive())
            return {"ok": True}
        self.state.restore_all = slow
        t = threading.Thread(target=app._call, args=("/api/restore", b"{}"))
        t.start()
        doing.wait(3)
        app._call("/api/bye", b"{}")
        app._call("/api/stop", b"{}")
        self.assertTrue(self.stopped(5))
        t.join()
        self.assertEqual(done, [True])

    def test_other_sites_cant_stop_it(self):
        from urllib.error import HTTPError
        from urllib.request import Request, urlopen
        for path in ("/api/bye", "/api/stop"):
            with self.assertRaises(HTTPError):
                urlopen(Request(f"http://{app.HOST}:{app.PORT}{path}", b"{}", {"Origin": "https://example.com"}))
        self.assertFalse(self.stopped(1.2))

    def test_second_start(self):
        with self.assertRaises(OSError):                             # Windows must refuse a second copy, too
            app.Server((app.HOST, app.PORT), app.make_handler(self.state))
        with unittest.mock.patch.object(app, "open_page") as opened:
            app._run(True)
        opened.assert_called_once()
        self.assertFalse(self.stopped(0.1))
        real = app._call
        with unittest.mock.patch.object(app, "_call", lambda p, d=None: (r := real(p, d)) and (dict(r, version="0.1") if "version" in r else r)):
            self.assertTrue(app._make_room())                        # another version is asked to stop
        self.assertTrue(self.stopped(3))

    def test_window(self):
        url = "http://127.0.0.1:1/"
        with unittest.mock.patch.object(app.subprocess, "Popen") as popen, unittest.mock.patch.object(app.webbrowser, "open") as page:
            with unittest.mock.patch.object(app, "_window_browser", lambda: "chrome.exe"):
                app.open_page(url)
                self.assertIn(f"--app={url}", popen.call_args[0][0])
                page.assert_not_called()
                popen.side_effect = OSError("no")
                app.open_page(url)
            with unittest.mock.patch.object(app, "_window_browser", lambda: None):
                app.open_page(url)
        self.assertEqual(page.call_count, 2)
        exe = app._window_browser()                                  # reads the real registry on Windows
        self.assertTrue(exe is None or os.path.isfile(exe))

    def test_page_says_goodbye(self):
        with open(app.UI, encoding="utf-8") as f:
            self.assertIn('sendBeacon("/api/bye"', f.read())


if __name__ == "__main__":
    unittest.main()
