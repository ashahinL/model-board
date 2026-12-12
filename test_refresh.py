import json
import re
import unittest

import refresh


FULL = {
    "id": "a1",
    "name": "GPT-6.3 Astra (Max)",
    "slug": "gpt-6-3-astra-max",
    "release_date": "2026-12-11",
    "model_creator": {"name": "OpenAI"},
    "evaluations": {"artificial_analysis_intelligence_index": 64, "artificial_analysis_coding_index": None},
    "artificial_analysis_intelligence_index_cost": {"total_cost": 5799.8, "cost_per_task": {"total_cost": 6.13}},
    "pricing": {"price_1m_input_tokens": 8, "price_1m_output_tokens": 40},
    "performance": {"median_output_tokens_per_second": None},
    "performance_v3": {"mean_output_tokens_per_second": 171, "mean_time_to_first_token_seconds": 10.16},
}

EMPTY = {"id": "b2", "name": "Old Model", "evaluations": None, "pricing": None, "performance": None,
         "performance_v3": None, "model_creator": None, "release_date": None,
         "artificial_analysis_intelligence_index_cost": None}


class NormalizeTests(unittest.TestCase):
    def test_full_record(self):
        m = refresh.normalize(FULL)
        self.assertEqual((m["name"], m["variant"], m["lab"]), ("GPT-6.3 Astra", "Max", "OpenAI"))
        self.assertEqual((m["intelligence"], m["cost"], m["costPerTask"]), (64, 5799.8, 6.13))
        self.assertEqual((m["priceOut"], m["speed"], m["ttft"]), (40, 171, 10.16))
        self.assertIsNone(m["coding"])

    def test_record_with_every_field_null(self):
        m = refresh.normalize(EMPTY)
        self.assertEqual((m["name"], m["variant"], m["lab"]), ("Old Model", "Default", "Unknown"))
        self.assertTrue(all(m[k] is None for k in ("intelligence", "cost", "priceIn", "speed", "ttft")))

    def test_variant_with_comma_stays_whole(self):
        self.assertEqual(refresh.split_name("GPT-6 Sol (Daybreak Blue, max)"), ("GPT-6 Sol", "Daybreak Blue, max"))


class BuildHtmlTests(unittest.TestCase):
    def test_script_closing_tag_in_data_cannot_break_page(self):
        payload = {"fetchedAt": "x", "models": [{"name": "</script><b>x</b>"}]}
        html = refresh.build_html(payload)
        self.assertEqual(len(re.findall(r"</script>", html)), 1)
        embedded = re.search(r"const DATA = (.*?);\n", html, re.S).group(1)
        self.assertEqual(json.loads(embedded), payload)


if __name__ == "__main__":
    unittest.main()
