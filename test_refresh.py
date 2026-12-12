import json
import re
import unittest

import refresh


def raw(name, lab="OpenAI", released="2026-12-01", index=50, out_price=10, cost=1.0, **extra):
    return {
        "id": f"id-{name}-{lab}",
        "name": name,
        "slug": refresh.slugify(name),
        "release_date": released,
        "model_creator": {"name": lab},
        "evaluations": {"artificial_analysis_intelligence_index": index},
        "artificial_analysis_intelligence_index_cost": {"total_cost": cost * 900, "cost_per_task": {"total_cost": cost}},
        "pricing": {"price_1m_input_tokens": 1, "price_1m_output_tokens": out_price},
        "performance": None,
        "performance_v3": {"mean_output_tokens_per_second": 100, "mean_time_to_first_token_seconds": 1.5},
        **extra,
    }


class SplitNameTests(unittest.TestCase):
    def test_effort_in_parentheses(self):
        self.assertEqual(refresh.split_name("GPT-6.3 Astra (Max)"), ("GPT-6.3 Astra", ("max", "Max", 60)))

    def test_non_reasoning_means_effort_none(self):
        family, effort = refresh.split_name("Qwen4 35B A3B (Non-reasoning)")
        self.assertEqual((family, effort[0], effort[2]), ("Qwen4 35B A3B", "none", 0))

    def test_no_parentheses_is_default_effort(self):
        self.assertEqual(refresh.split_name("Command A"), ("Command A", ("default", "Default", 35)))

    def test_qualifier_stays_in_family_and_effort_is_split_off(self):
        family, effort = refresh.split_name("GPT-6 Sol (Daybreak Blue, max)")
        self.assertEqual((family, effort[0]), ("GPT-6 Sol (Daybreak Blue)", "max"))

    def test_date_qualifier_keeps_versions_apart(self):
        self.assertEqual(refresh.split_name("GPT-4o (Nov '24)")[0], "GPT-4o (Nov '24)")

    def test_fallback_notes_are_dropped(self):
        family, effort = refresh.split_name("GLM-5.4 (High, default fallback)")
        self.assertEqual((family, effort[0]), ("GLM-5.4", "high"))

    def test_highest_effort_wins_when_several_are_listed(self):
        self.assertEqual(refresh.split_name("Foo (Non-reasoning, High)")[1][0], "high")


class NormalizeTests(unittest.TestCase):
    def test_full_record(self):
        m = refresh.normalize(raw("GPT-6.3 Astra (Max)", index=64, cost=6.13))
        self.assertEqual((m["family"], m["name"], m["effort"], m["lab"]), ("gpt-6-3-astra", "GPT-6.3 Astra", "max", "openai"))
        self.assertEqual((m["intelligence"], m["cost"], m["costTotal"]), (64, 6.13, 6.13 * 900))
        self.assertEqual((m["outputPrice"], m["speed"], m["ttft"]), (10, 100, 1.5))

    def test_record_with_every_field_null(self):
        empty = {"id": "b2", "name": "Old Model", "evaluations": None, "pricing": None, "performance": None,
                 "performance_v3": None, "model_creator": None, "release_date": None,
                 "artificial_analysis_intelligence_index_cost": None}
        m = refresh.normalize(empty)
        self.assertEqual((m["name"], m["effort"], m["lab"]), ("Old Model", "default", "unknown"))
        self.assertFalse(refresh.has_data(m))

    def test_spacexai_uses_the_xai_logo_id(self):
        self.assertEqual(refresh.normalize(raw("Grok 4.7", lab="SpaceXAI"))["lab"], "xai")

    def test_only_present_scores_are_kept(self):
        m = refresh.normalize(raw("Foo"))
        self.assertEqual(m["scores"], {"intelligence": 50})


class GroupTests(unittest.TestCase):
    def payload(self, items):
        return refresh.build_payload(items)

    def test_frontier_is_top_families_by_score_from_any_lab_and_any_date(self):
        items = [raw(f"GPT {i}", index=40 + i) for i in range(12)]
        items += [raw("Kimi A", lab="Kimi", index=90), raw("GPT Ancient", index=95, released="2025-01-01")]
        items += [raw("Low A", lab="Kimi", index=1), raw("Low B", lab="Kimi", index=2)]
        ids = [g["family"] for g in self.payload(items)["groups"]["frontier"]]
        self.assertEqual(len(ids), 15)
        self.assertEqual(ids[:3], ["gpt-ancient", "kimi-a", "gpt-11"])
        self.assertEqual(ids[-1], "low-b")

    def test_family_counts_once_using_its_best_variant(self):
        items = [raw("GPT X (Low)", index=30), raw("GPT X (High)", index=70), raw("Kimi A", lab="Kimi", index=50)]
        self.assertEqual([g["family"] for g in self.payload(items)["groups"]["frontier"]], ["gpt-x", "kimi-a"])

    def test_models_without_any_data_are_dropped(self):
        items = [raw("Has Data"), {"id": "x", "name": "Empty", "evaluations": None, "pricing": None,
                                    "performance": None, "performance_v3": None, "model_creator": None,
                                    "release_date": "2026-12-01", "artificial_analysis_intelligence_index_cost": None}]
        self.assertEqual([m["name"] for m in self.payload(items)["models"]], ["Has Data"])

    def test_old_models_are_flagged(self):
        items = [raw("New", released="2026-12-01"), raw("Old", released="2025-06-01")]
        flags = {m["name"]: m["older"] for m in self.payload(items)["models"]}
        self.assertEqual(flags, {"New": False, "Old": True})

    def test_empty_input_gives_empty_groups(self):
        self.assertEqual(self.payload([])["groups"], {"frontier": []})


class BuildHtmlTests(unittest.TestCase):
    def test_script_closing_tag_in_data_cannot_break_page(self):
        payload = {"fetchedAt": "x", "models": [{"name": "</script><b>x</b>"}], "groups": {}}
        html = refresh.build_html(payload)
        self.assertEqual(len(re.findall(r"</script>", html)), 2)
        embedded = re.search(r"const DATA = (.*?);\n", html, re.S).group(1)
        self.assertEqual(json.loads(embedded), payload)

    def test_logos_are_embedded(self):
        html = refresh.build_html({"fetchedAt": "x", "models": [], "groups": {}})
        logos = json.loads(re.search(r"const LOGOS = (.*?);\n", html, re.S).group(1))
        self.assertIn("openai", logos)


if __name__ == "__main__":
    unittest.main()
