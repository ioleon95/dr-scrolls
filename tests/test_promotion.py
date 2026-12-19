import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import server
from tools import promote_catalog as promote


class PromotionTests(unittest.TestCase):
    def test_review_apply_retry_and_concurrent_edit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            candidate = root / "candidate.json"
            candidate.write_text('{"_meta":{"gods":{}},"verses":[{"id":"game"}]}')
            previous = b'{"_meta":{"gods":{}},"verses":[{"id":"shared"}]}'
            current = previous
            puts = []

            def request(method, body=None, etag=None):
                nonlocal current
                if method == "PUT":
                    self.assertEqual(etag, server.revision(current))
                    current = body
                    puts.append(body)
                return current, server.revision(current)

            def run(mode):
                with patch("sys.argv", ["promote", mode, str(candidate), str(root / "review")]):
                    promote.main()

            with patch.object(promote, "request", request):
                run("review")
                self.assertEqual((root / "review/previous-catalog.json").read_bytes(), previous)
                self.assertEqual(json.loads((root / "review/review.json").read_bytes())["shared_only_ids"], ["shared"])
                current = previous + b" "
                with self.assertRaises(SystemExit):
                    run("apply")
                self.assertFalse(puts)
                current = previous
                run("apply")
                run("apply")
                self.assertEqual(puts, [candidate.read_bytes()])
