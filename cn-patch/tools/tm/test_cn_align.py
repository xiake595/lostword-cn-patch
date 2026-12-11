"""F6 回归：cn_align 的译文判定（非译文不得记 translated）。"""
import unittest

from cn_align import cell_status


class CellStatusTest(unittest.TestCase):
    def test_chinese_is_translated(self):
        self.assertEqual(cell_status(False, "击破敌人", "Defeat the enemy"), "translated")

    def test_kana_is_suspect(self):
        self.assertEqual(cell_status(False, "れいせん", "Reisen"), "suspect")
        # 长音符不是假名残留（「可乐好温啊ー！」是中文句末语气）
        self.assertEqual(cell_status(False, "可乐好温啊ー！", "So cool!"), "translated")

    def test_same_as_english_is_untranslated(self):
        self.assertEqual(cell_status(False, "Errand", "Errand"), "untranslated")

    def test_key_name_is_non_text(self):
        self.assertEqual(cell_status(False, "APP_MISSION_TITLE_NAME", "Mission"), "cn_nontext")

    def test_placeholder_is_non_text(self):
        self.assertEqual(cell_status(False, "-", "Deals damage"), "cn_nontext")
        self.assertEqual(cell_status(False, "？？？", "???"), "cn_nontext")

    def test_numeric_setting_is_non_text(self):
        self.assertEqual(cell_status(False, "9999999", "999999"), "cn_nontext")

    def test_misaligned_row_wins(self):
        self.assertEqual(cell_status(True, "击破敌人", "Defeat the enemy"), "misaligned")


if __name__ == "__main__":
    unittest.main()
