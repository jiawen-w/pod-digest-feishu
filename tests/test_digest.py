import unittest
from unittest.mock import patch

import pod_digest

SAMPLE_YT_XML = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015"
      xmlns:media="http://search.yahoo.com/mrss/"
      xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <yt:videoId>abc123XYZ</yt:videoId>
    <title>Test AI Interview</title>
    <published>2026-12-27T10:00:00+00:00</published>
    <media:group>
      <media:description>Key takeaways from the episode.</media:description>
    </media:group>
  </entry>
</feed>
"""

SAMPLE_XYZ_HTML = """<!doctype html><html><body>
<script id="__NEXT_DATA__" type="application/json">
{"props":{"pageProps":{"podcast":{"title":"测试播客","episodes":[
  {"eid":"ep001","title":"第1期：AI工程实战","pubDate":"2026-12-27T08:00:00Z","shownotes":"本期聊了真实踩坑经验。"}
]}}}}
</script></body></html>"""


class TestPodDigest(unittest.TestCase):
    @patch("pod_digest.fetch_text", return_value=SAMPLE_YT_XML)
    def test_poll_youtube(self, _mock):
        eps = pod_digest.poll_youtube("UC_TEST", "Test Channel")
        self.assertEqual(len(eps), 1)
        self.assertEqual(eps[0]["id"], "yt:abc123XYZ")
        self.assertEqual(eps[0]["title"], "Test AI Interview")

    @patch("pod_digest.fetch_text", return_value=SAMPLE_XYZ_HTML)
    def test_poll_xiaoyuzhou(self, _mock):
        eps = pod_digest.poll_xiaoyuzhou("https://www.xiaoyuzhoufm.com/podcast/test", "")
        self.assertEqual(len(eps), 1)
        self.assertEqual(eps[0]["id"], "xyz:ep001")
        self.assertEqual(eps[0]["channel"], "测试播客")


if __name__ == "__main__":
    unittest.main()
