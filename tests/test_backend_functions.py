import os
import sys
import tempfile
import unittest
from unittest.mock import patch
import fitz

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.pdf.bounding_box import expand_bbox
from backend.pdf.utils import (
    generate_pdf_checksum,
    generate_pdf_checksum_from_bytes,
    extract_answer_key_by_question,
    attach_rubrics,
)
from backend.pdf.question_parser import question_parser
from backend.pdf.answer_locator import answer_locator
from backend.db import connection as db_conn
from backend.db.queries import get_cached_questions, save_cached_questions
from backend.routers.extract import _needs_ai_fallback
from backend.routers.evaluate import _pad_bbox


def _make_sample_qp_pdf(path: str) -> None:
    doc = fitz.open()
    p1 = doc.new_page()
    p1.insert_text((50, 60), "Section A - Each question carries 4 marks")
    p1.insert_text((50, 90), "1. Explain photosynthesis briefly.")
    p1.insert_text((50, 130), "2. Define inertia. [2]")
    p1.insert_text((50, 170), "3. State Ohm's law.")
    p2 = doc.new_page()
    p2.insert_text((50, 60), "ANSWER KEY")
    p2.insert_text((50, 90), "1. Process by which plants convert light into chemical energy.")
    p2.insert_text((50, 120), "2. Resistance of an object to change its state of motion.")
    p2.insert_text((50, 150), "3. V = I * R at constant temperature.")
    doc.save(path)
    doc.close()


class TestBackendFunctions(unittest.TestCase):
    def test_expand_bbox(self):
        b1 = expand_bbox(None, {"x0": 10, "y0": 20, "x1": 50, "y1": 40})
        b2 = expand_bbox(b1, {"x0": 5, "y0": 25, "x1": 80, "y1": 60})
        self.assertEqual(b2, {"x0": 5, "y0": 20, "x1": 80, "y1": 60})

    def test_pad_bbox_clamps_to_image_bounds(self):
        padded = _pad_bbox({
            "page": 1,
            "bbox": {"x0": 2, "y0": 3, "x1": 98, "y1": 97},
            "img_width": 100,
            "img_height": 100,
        })
        self.assertEqual(padded["bbox"], {"x0": 0, "y0": 0, "x1": 100, "y1": 100})

    def test_question_parser_and_answer_key_utils(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = os.path.join(tmpdir, "qp.pdf")
            _make_sample_qp_pdf(pdf_path)

            checksum_file = generate_pdf_checksum(pdf_path)
            with open(pdf_path, "rb") as f:
                self.assertEqual(checksum_file, generate_pdf_checksum_from_bytes(f.read()))

            qs, ak_page = question_parser.parse_pdf(pdf_path)
            self.assertEqual(len(qs), 3)
            self.assertEqual(ak_page, 1)
            self.assertEqual(qs[0]["marks"], 4)
            self.assertEqual(qs[1]["marks"], 2)

            ak_map = extract_answer_key_by_question(pdf_path, ak_page)
            self.assertIn("1", ak_map)
            self.assertIn("chemical energy", ak_map["1"].lower())

            enriched = attach_rubrics(qs, ak_map)
            self.assertEqual(enriched[2]["answer_key"], ak_map["3"])

            self.assertFalse(_needs_ai_fallback(pdf_path, qs, ak_page))
            self.assertTrue(_needs_ai_fallback(pdf_path, [], ak_page))

    def test_answer_locator_and_empty_ocr_guard(self):
        qs = [{"id": "1"}, {"id": "2"}]
        empty_res, ongoing = answer_locator.locate_answers({}, qs, None)
        self.assertEqual(empty_res, {})
        self.assertIsNone(ongoing)

        ocr_data = {
            "text": ["Ans", "1.", "Light", "energy", "Ana", "2.", "Inertia"],
            "conf": [90, 90, 85, 85, 80, 85, 85],
            "block_num": [1, 1, 1, 1, 2, 2, 2],
            "par_num": [1, 1, 1, 1, 1, 1, 1],
            "line_num": [1, 1, 2, 2, 1, 1, 2],
            "left": [10, 40, 10, 50, 10, 40, 10],
            "top": [10, 10, 30, 30, 80, 80, 100],
            "width": [25, 20, 35, 40, 25, 20, 50],
            "height": [15, 15, 15, 15, 15, 15, 15],
        }
        mapped, ongoing = answer_locator.locate_answers(ocr_data, qs, None)
        self.assertIn("1", mapped)
        self.assertIn("2", mapped)
        self.assertEqual(ongoing, "2")

    def test_sqlite_checksum_cache_roundtrip(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            test_db = os.path.join(tmpdir, "test_cache.db")
            with patch.object(db_conn, "DB_PATH", test_db):
                db_conn.init_db()
                self.assertIsNone(get_cached_questions("abc123"))
                save_cached_questions("abc123", [{"id": "1", "text": "Q1", "marks": 4}])
                cached = get_cached_questions("abc123")
                self.assertEqual(len(cached), 1)
                self.assertEqual(cached[0]["marks"], 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
