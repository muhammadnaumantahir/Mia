from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient
from mia.app import app
from mia.application import desktop
from mia.sps.layers.governance.modules.approval_gates import desktop as gate

class Desktop(TestCase):
    def setUp(self):
        self.client=TestClient(app)
        self.enabled=self.enterContext(patch.object(desktop,"available",return_value=True))
        self.confirm=self.enterContext(patch.object(desktop.windows,"confirm",return_value=True))
        home=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(Path,"home",return_value=home))
        (home/"Documents").mkdir()
        self.src=home/"Documents/file.txt"
        self.dst=home/"Documents/new.txt"
        self.src.write_text("first")

    def post(self,op="copy",source="Documents/file.txt",dest="Documents/new.txt",step="review"):
        return self.client.post("/api/desktop/"+step,headers={"x-mia-desktop":"1"},
            json=dict(action=op,value=source,destination=dest))

    def approve(self,r):
        return self.post("approve",r.json()["review"],step="approve")

    def test_copy(self):
        r=self.post()
        self.assertFalse(self.dst.exists())
        undo=self.approve(r)
        self.assertEqual(self.dst.read_text(),"first")
        self.assertEqual(self.approve(r).status_code,409)
        self.assertEqual(self.approve(undo).status_code,200)
        self.assertFalse(self.dst.exists())

    def test_move(self):
        undo=self.approve(self.post("move"))
        self.assertFalse(self.src.exists())
        self.assertEqual(self.approve(undo).status_code,200)
        self.assertEqual(self.src.read_text(),"first")

    def test_stale(self):
        r=self.post()
        self.src.write_text("changed")
        self.assertEqual(self.approve(r).status_code,409)
        undo=self.approve(self.post())
        self.dst.write_text("new")
        self.assertEqual(self.approve(undo).status_code,409)
        self.assertEqual(self.dst.read_text(),"new")

    def test_cancel_expiry_disabled(self):
        r=self.post()
        self.post("cancel",r.json()["review"],step="cancel")
        self.assertEqual(self.approve(r).status_code,409)
        self.confirm.return_value=False
        self.assertEqual(self.approve(self.post()).json()["status"],"Cancelled")
        self.assertFalse(self.dst.exists())
        r=self.post()
        with patch.object(gate,"monotonic",return_value=10**15):
            self.assertEqual(self.approve(r).status_code,409)
        self.enabled.return_value=False
        self.assertEqual(self.post().status_code,403)

    def test_invalid(self):
        for action,value in [("open app","shell"),("open website","file:///x"),("open folder","Documents/.."),("copy","Documents/../file.txt"),("key","Enter")]:
            self.assertEqual(self.post(action,value).status_code,409)
        self.dst.write_text("existing")
        self.assertEqual(self.post().status_code,409)

    def test_devices(self):
        with patch.object(desktop.pilot,"adjust") as adjust:
            for name,level in [("volume","0"),("brightness","55")]:
                r=self.post(name,level)
                self.assertEqual(r.status_code,200)
                self.approve(r)
                adjust.assert_called_with(name,int(level))
            self.assertEqual(self.post("brightness","0").status_code,409)
            self.assertEqual(self.post("volume","101").status_code,409)

    def test_folders(self):
        self.approve(self.post("create folder","Documents/Reports"))
        self.assertIn("Reports",self.approve(self.post("list folder","Documents")).json()["status"])
        self.assertEqual(self.post("create folder","Documents/../X").status_code,409)

    def test_pilot(self):
        with patch.object(desktop.windows,"windows",return_value=[(4,9,"Demo")]),patch.object(desktop.windows,"execute") as execute:
            plan=desktop.prepare(desktop.Action(action="desktop pilot",hwnd=4,value="move 10 20 | click 10 20 | key Tab"))
            execute.assert_not_called()
            desktop.perform(plan)
            self.assertEqual([x.args[1] for x in execute.call_args_list],["move pointer","click","key"])
        with patch.object(desktop.pilot,"propose",return_value="https://example.org | link About | down"),patch.object(desktop.pilot,"browser",return_value="About us") as browser:
            r=self.post("browser pilot","read about page","local")
            browser.assert_not_called()
            self.assertIn("link About",r.json()["summary"])
            self.assertEqual(self.approve(r).json()["status"],"About us")
        self.assertEqual(self.post("browser pilot","file:///tmp | down","").status_code,409)

    def test_launch(self):
        with patch.object(desktop.webbrowser,"open",return_value=True) as launch:
            r=self.post("open website","https://example.org")
            launch.assert_not_called()
            self.approve(r)
            launch.assert_called_once_with("https://example.org")

    def test_window_guard_and_dispatch(self):
        import sys
        from unittest.mock import Mock
        user=Mock()
        gui=Mock()
        api=Mock()
        gui.GetForegroundWindow.return_value=7
        gui.IsIconic.return_value=False
        api.GetAsyncKeyState.return_value=0
        target=(7,8,"Editor")
        with patch.dict(sys.modules,win32gui=gui,win32api=api), patch.object(desktop.windows.ctypes,"windll",Mock(user32=user),create=True), patch.object(desktop.windows,"windows",return_value=[target]) as current:
            desktop.windows.execute(target,"key","Tab",0,0)
            self.assertEqual(user.keybd_event.call_count,2)
            current.return_value=[(7,8,"Other")]
            with self.assertRaises(ValueError):
                desktop.windows.execute(target,"key","Tab",0,0)
            self.assertEqual(user.keybd_event.call_count,2)
