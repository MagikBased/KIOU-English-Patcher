from __future__ import annotations

import csv
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
JAPANESE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
SPRITE_NAME = re.compile(r'<sprite\s+name="([^"]+)"\s*>', re.IGNORECASE)


class TranslationSafetyTests(unittest.TestCase):
    def test_match_start_sprite_names_are_not_translation_sources(self) -> None:
        reserved = {"対", "局", "開", "始"}
        with (ROOT / "translations/remote_ui.csv").open(encoding="utf-8-sig", newline="") as handle:
            translated = {row.get("source", "") for row in csv.DictReader(handle)}
        self.assertTrue(reserved.isdisjoint(translated))

    def test_japanese_sprite_asset_names_are_never_translated(self) -> None:
        for relative in ["translations/local_ui.csv", "translations/remote_ui.csv"]:
            with (ROOT / relative).open(encoding="utf-8-sig", newline="") as handle:
                for line_number, row in enumerate(csv.DictReader(handle), 2):
                    source_names = SPRITE_NAME.findall(row.get("source", ""))
                    if not any(JAPANESE.search(name) for name in source_names):
                        continue
                    target_names = SPRITE_NAME.findall(row.get("target", ""))
                    self.assertEqual(
                        source_names,
                        target_names,
                        f"{relative}:{line_number} translates a sprite asset name",
                    )


if __name__ == "__main__":
    unittest.main()
