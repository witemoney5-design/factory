"""Connectors against recorded responses: parsing, cache, rate limit, backoff, 'unavailable' instead of failure."""
from __future__ import annotations

import json
import unittest

from pipelines.research.connectors import base, chronicling_america as ca, crossref, internet_archive as ia, loc, nasa_images, stubs, wikidata, wikipedia
from tests.test_research_kit import ResearchCase, fixture


class Connectors(ResearchCase):
    def test_wikidata_parse_and_query(self):
        self.route({"query.wikidata.org": fixture("wikidata")})
        leads = wikidata.leads(["Q852190"], limit=3)
        self.assertTrue(leads)
        self.assertTrue(all(x["qid"].startswith("Q") and x["kind"] == "tertiary" for x in leads))
        self.assertIn("SELECT", self.net.last_data.decode() or "")
        q = wikidata.class_query(["Q1"], min_sitelinks=6, max_sitelinks=70, limit=5, prop="P166")
        self.assertIn("wdt:P166", q)
        self.assertIn("LIMIT 5", q)
        lq = wikidata.class_query([], min_sitelinks=1, max_sitelinks=9, limit=5, labels=["coincidence"])
        self.assertIn('"coincidence"@en', lq)

    def test_unlabelled_rows_are_dropped(self):
        rows = [{"item": "http://www.wikidata.org/entity/Q9", "itemLabel": "Q9", "sl": "9"}]
        self.assertEqual(wikidata.parse_rows(rows), [])

    def test_loc_and_chronicling_america(self):
        self.route({"www.loc.gov/search": fixture("loc"), "www.loc.gov/collections/chronicling": fixture("chron")})
        r = loc.count_and_hits("Nome serum run", 2)
        self.assertGreater(r["total"], 0)
        self.assertEqual(r["hits"][0]["kind"], "primary")
        self.assertIn("www.loc.gov/search/", self.net.calls[0])
        r2 = ca.count_and_hits("Nome serum", 2)
        self.assertIn("chronicling-america", self.net.calls[-1])
        self.assertTrue(r2["hits"][0]["url"].startswith("https://www.loc.gov/"))

    def test_other_archives(self):
        self.route({"archive.org": fixture("ia"), "images-api.nasa.gov": fixture("nasa"), "api.crossref.org": fixture("crossref")})
        self.assertTrue(ia.count_and_hits("shipwreck")["hits"][0]["url"].startswith("https://archive.org/details/"))
        n = nasa_images.count_and_hits("apollo 13")
        self.assertTrue(n["hits"][0]["url"].startswith("https://images.nasa.gov/details/"))
        c = crossref.count_and_hits("shipwreck")
        self.assertTrue(c["hits"][0]["url"].startswith("https://doi.org/"))

    def test_user_agent_and_no_personal_data(self):
        self.route({"api.crossref.org": fixture("crossref")})
        crossref.count_and_hits("x")
        self.assertEqual(self.net.last_headers["User-Agent"], "FACTORY-research/0.1 (open-source story research)")
        self.assertNotIn("mailto", self.net.calls[0])

    def test_cache_hit_avoids_network(self):
        self.route({"api.crossref.org": fixture("crossref")})
        crossref.count_and_hits("x")
        crossref.count_and_hits("x")
        self.assertEqual(len(self.net.calls), 1)
        self.assertEqual(base.stats["cache_hits"] >= 1, True)

    def test_cache_expires(self):
        self.route({"api.crossref.org": fixture("crossref")})
        base.get("https://api.crossref.org/works", {"a": 1}, ttl=0)
        base.get("https://api.crossref.org/works", {"a": 1}, ttl=0)
        self.assertEqual(len(self.net.calls), 2)

    def test_rate_limit_one_per_second_per_host(self):
        t = [0.0]
        base._clock = lambda: t[0]
        self.slept.clear()

        def sleep(s):
            self.slept.append(s)
            t[0] += s
        base._sleep = sleep
        self.route({"api.crossref.org": fixture("crossref")})
        for i in range(3):
            base.get("https://api.crossref.org/works", {"q": i})
        self.assertEqual(len(self.slept), 2)
        self.assertTrue(all(abs(s - 1.0) < 1e-6 for s in self.slept))

    def test_429_backoff_then_unavailable(self):
        self.net.routes["en.wikipedia.org"] = (429, "slow down")
        r = base.safe(wikipedia.search, "Balto")
        self.assertEqual(r["status"], "unavailable")
        self.assertIn("429", r["reason"])
        self.assertEqual(len(self.net.calls), base.RETRIES)
        self.assertEqual(wikipedia.status()["status"], "unavailable")

    def test_429_then_success_retries(self):
        seq = [(429, ""), (200, json.dumps(fixture("crossref")))]
        calls = []

        def http(url, data, headers):
            calls.append(url)
            return seq[min(len(calls) - 1, 1)]
        base._http = http
        self.assertTrue(crossref.search("x"))
        self.assertEqual(len(calls), 2)

    def test_403_is_unavailable_without_retry(self):
        self.net.routes["en.wikipedia.org"] = (403, "forbidden")
        r = base.safe(wikipedia.summary, "Balto")
        self.assertEqual(r["status"], "unavailable")
        self.assertEqual(len(self.net.calls), 1)

    def test_wikipedia_parses_when_reachable(self):
        self.route({"en.wikipedia.org": json.dumps({"query": {"search": [{"title": "Balto", "snippet": "dog", "timestamp": "2024-01-01T00:00:00Z"}]}})})
        h = wikipedia.search("Balto")
        self.assertEqual(h[0]["kind"], "tertiary")

    def test_network_error_is_unavailable(self):
        def boom(url, data, headers):
            raise base.Unavailable("network error: offline")
        base._http = boom
        self.assertEqual(base.safe(loc.search, "x")["status"], "unavailable")

    def test_stubs_report_unavailable(self):
        for f in (stubs.reddit, stubs.google_trends):
            r = f("x")
            self.assertEqual(r["status"], "unavailable")
            self.assertIn("needs API access", r["reason"])
            self.assertEqual(r["items"], [])


if __name__ == "__main__":
    unittest.main()
