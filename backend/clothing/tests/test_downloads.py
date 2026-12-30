from ..admin_chat import handle_admin_chat
from ..services import exports
from .base import SeededTestCase


class DownloadTests(SeededTestCase):
    def test_every_file_builds(self):
        for d in exports.DATASETS:
            for f in exports.FORMATS:
                self.assertGreater(len(exports.build(d, f)), 50, (d, f))

    def test_chat_asks_then_gives_button(self):
        self.assertIn("Which format", handle_admin_chat(self.sid, "download stocks")["reply"])
        card = handle_admin_chat(self.sid, "PDF")["cards"][0]
        self.assertEqual((card["type"], card["files"][0]["format"]), ("download", "pdf"))
