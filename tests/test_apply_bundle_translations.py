from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from apply_bundle_translations import replace_strings  # noqa: E402


class ReplaceStringsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.translations = {
            "徳永利蔵": "Tokunaga Rizo",
            "徳永 利蔵": "Tokunaga Rizo",
            "ソフィア": "Sophia",
            "七星 みくり": "Nanahoshi Mikuri",
            "七星みくり": "Nanahoshi Mikuri",
            "台詞": "Dialogue",
        }

    def cpu_match_tree(self, opponent_name: str) -> dict[str, object]:
        return {
            "_commands": [
                {
                    "CommandName": "CPU_MATCH",
                    "Args": [{"Key": "opponentName", "Value": opponent_name}],
                }
            ],
            "visible": "台詞",
        }

    def test_preserves_original_cpu_match_opponent_name(self) -> None:
        tree, count = replace_strings(self.cpu_match_tree("ソフィア"), self.translations)
        command = tree["_commands"][0]
        self.assertEqual(command["Args"][0]["Value"], "ソフィア")
        self.assertEqual(tree["visible"], "Dialogue")
        self.assertEqual(count, 1)

    def test_repairs_previously_translated_cpu_match_opponent_name(self) -> None:
        tree, count = replace_strings(self.cpu_match_tree("Nanahoshi Mikuri"), self.translations)
        command = tree["_commands"][0]
        self.assertEqual(command["Args"][0]["Value"], "七星みくり")
        self.assertEqual(tree["visible"], "Dialogue")
        self.assertEqual(count, 2)

    def test_translates_same_name_in_visible_context(self) -> None:
        tree = {"CommandName": "DIALOGUE_SHOW", "Args": [{"Key": "speaker", "Value": "ソフィア"}]}
        tree, count = replace_strings(tree, self.translations)
        self.assertEqual(tree["Args"][0]["Value"], "Sophia")
        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
