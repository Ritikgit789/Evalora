import os
import re
import time
import json
import PIL.Image
import google.generativeai as genai


class GeminiService:
    def __init__(self):
        from dotenv import load_dotenv
        load_dotenv(dotenv_path=r'd:\veda\.env')

        api_key = os.environ.get("GEMINI_API_KEY", "")
        genai.configure(api_key=api_key)
        self.vision_model = genai.GenerativeModel('gemini-3.5-flash-lite')
        self.min_delay = float(os.environ.get("GEMINI_MIN_DELAY", "0.8"))
        self._last_call_ts = 0.0

    def _generate_with_retry(self, contents, max_retries: int = 3):
        """Rate-limited Gemini call with exponential backoff on 429/quota errors."""
        for attempt in range(max_retries):
            elapsed = time.time() - self._last_call_ts
            if elapsed < self.min_delay:
                time.sleep(self.min_delay - elapsed)
            try:
                self._last_call_ts = time.time()
                return self.vision_model.generate_content(
                    contents,
                    generation_config={
                        "response_mime_type": "application/json",
                        "temperature": 0.0,
                    }
                )
            except Exception as e:
                err_str = str(e).lower()
                is_rate_limit = "429" in err_str or "quota" in err_str or "resourceexhausted" in err_str
                if is_rate_limit and attempt < max_retries - 1:
                    wait_s = (2 ** attempt) * 3.0
                    print(f"Gemini rate limit hit, retrying in {wait_s}s...")
                    time.sleep(wait_s)
                    continue
                raise

    def _parse_json(self, raw_text: str):
        """Safely extract and parse JSON object or array from model output."""
        text = raw_text.strip()
        if text.startswith("```"):
            text = re.sub(r'^```(?:json)?\s*', '', text)
            text = re.sub(r'\s*```$', '', text).strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r'(\{.*\}|\[.*\])', text, re.DOTALL)
            if match:
                return json.loads(match.group(1))
            raise

    def _clamp_eval_result(self, result: dict, max_marks: int) -> dict:
        raw_marks = result.get("marks_awarded", 0)
        try:
            marks = float(raw_marks)
        except (TypeError, ValueError):
            marks = 0.0
        marks = max(0.0, min(float(max_marks), marks))
        if marks.is_integer():
            marks = int(marks)

        return {
            "marks_awarded": marks,
            "total_marks": max_marks,
            "evaluation": result.get("evaluation", "Unknown"),
            "feedback": result.get("feedback", "Could not parse feedback."),
            "insight": result.get("insight", ""),
            "confidence_score": result.get("confidence_score", 100),
            "requires_review": bool(result.get("requires_review", False)),
        }

    def evaluate_answer(self, question_text: str, answer_image_paths: list, max_marks: int = 2):
        """Uses Gemini to evaluate a single answer against a question. Supports multi-page images."""
        try:
            imgs = [PIL.Image.open(p) for p in answer_image_paths]
            prompt = f"""You are a strict but fair teacher grading an exam.
Question: {question_text}
Maximum Marks: {max_marks}

Look at the attached image(s) of the student's handwritten answer. The answer might span multiple pages.
Grade the student's answer out of {max_marks}.

Return ONLY a valid JSON object:
{{
    "marks_awarded": <number between 0 and {max_marks}>,
    "total_marks": {max_marks},
    "evaluation": "<Correct | Incorrect | Partial>",
    "feedback": "<Direct feedback to the student>",
    "insight": "<Brief AI insight on conceptual understanding or mistake>",
    "confidence_score": <number 0-100>,
    "requires_review": <boolean>
}}"""
            response = self._generate_with_retry([prompt] + imgs)
            result = self._parse_json(response.text)
            return self._clamp_eval_result(result, max_marks)
        except Exception as e:
            return {
                "marks_awarded": 0,
                "total_marks": max_marks,
                "evaluation": "Error",
                "feedback": f"Error during Gemini evaluation: {str(e)}",
                "insight": "",
                "confidence_score": 0,
                "requires_review": True
            }

    def evaluate_answers_batch(self, questions_batch: list, image_paths: list) -> dict:
        """
        Grades multiple questions in ONE Gemini Vision call using deduplicated page images.
        questions_batch: [{"id": str, "text": str, "max_marks": int, "pages": [1, ...]}]
        image_paths: list of (page_num, img_path) tuples in order.
        Returns dict mapping question_id -> clamped eval_result.
        """
        if not questions_batch:
            return {}
        try:
            imgs = [PIL.Image.open(p) for _, p in image_paths]
            page_list = [pg for pg, _ in image_paths]
            q_specs = [
                {
                    "question_id": str(q["id"]),
                    "max_marks": int(q["max_marks"]),
                    "answer_on_attached_pages": q["pages"],
                    "question_text": q["text"],
                }
                for q in questions_batch
            ]
            prompt = f"""You are a strict but fair teacher grading an exam.
Attached are answer sheet page images corresponding to page numbers: {page_list} (in the exact order attached).
Grade ALL of the following questions using the attached images:
{json.dumps(q_specs, ensure_ascii=False)}

Return ONLY a valid JSON array with one object per question_id:
[
    {{
        "question_id": "<exact question_id>",
        "marks_awarded": <number between 0 and max_marks>,
        "evaluation": "<Correct | Incorrect | Partial>",
        "feedback": "<Direct feedback to the student>",
        "insight": "<Brief AI insight on conceptual understanding or mistake>",
        "confidence_score": <number 0-100>,
        "requires_review": <boolean>
    }}
]"""
            response = self._generate_with_retry([prompt] + imgs)
            data = self._parse_json(response.text)
            if not isinstance(data, list):
                raise ValueError("Expected JSON array from batch evaluation")

            max_map = {str(q["id"]): int(q["max_marks"]) for q in questions_batch}
            out = {}
            for item in data:
                qid = str(item.get("question_id", ""))
                if qid in max_map:
                    out[qid] = self._clamp_eval_result(item, max_map[qid])
            return out
        except Exception as e:
            print(f"Batch evaluation failed ({e}), falling back to per-question for this batch.")
            return {}

    def _normalize_qid(self, qid: str) -> str:
        """Normalize 'Q1', 'Q.1', '1.', 'Ans 1' -> '1' for reliable matching."""
        s = str(qid).strip()
        m = re.match(r'^(?:ans|answer|q)?[\s\.\-:]*([0-9]+[a-z]?)\s*[\.\)]*$', s, re.IGNORECASE)
        return m.group(1).lower() if m else s.lower()

    def find_answers_on_page(self, image_path: str, missing_q_ids: list, continuation_ids: list = None) -> dict:
        """
        In ONE Gemini call per page, locates bounding boxes for any of missing_q_ids or continuation_ids present on this page.
        Returns dict: {q_id: {"x0": ..., "y0": ..., "x1": ..., "y1": ...}}.
        """
        if not missing_q_ids and not continuation_ids:
            return {}
        continuation_ids = continuation_ids or []
        all_target_ids = list(dict.fromkeys([str(x) for x in missing_q_ids] + [str(x) for x in continuation_ids]))
        try:
            img = PIL.Image.open(image_path)
            width, height = img.size
            cont_note = ""
            if continuation_ids:
                cont_note = (
                    f"\nIMPORTANT: Question(s) {continuation_ids} started on the PREVIOUS page and may "
                    f"continue at the TOP of this page WITHOUT a question number header. "
                    f"If there is unheaded handwritten text at the top of this page before the next question header, "
                    f"map that top region to {continuation_ids[0]}."
                )
            prompt = f"""Find the handwritten answers on this page for ANY of these Question IDs: {all_target_ids}.
{cont_note}
Scan the ENTIRE page carefully from the very TOP line to the very BOTTOM line — do NOT miss single-line answers near the bottom or top edge (such as "Ans 4." at the bottom).
Only include Question IDs whose handwritten answer actually appears in this image.
Return ONLY a JSON object mapping the exact Question ID string (from {all_target_ids}) to [ymin, xmin, ymax, xmax] scaled 0 to 1000:
{{"<question_id>": [ymin, xmin, ymax, xmax]}}
If none of these questions appear on this page, return {{}}."""
            response = self._generate_with_retry([prompt, img])
            data = self._parse_json(response.text)

            # Handle list-of-dicts fallback if model returns [{"question_id": ..., "box": ...}]
            if isinstance(data, list):
                merged = {}
                for item in data:
                    if isinstance(item, dict):
                        if "question_id" in item and "box" in item:
                            merged[str(item["question_id"])] = item["box"]
                        elif "id" in item and "box" in item:
                            merged[str(item["id"])] = item["box"]
                        else:
                            merged.update(item)
                data = merged

            if not isinstance(data, dict):
                print(f"Unexpected bbox JSON type on {image_path}: {type(data)}")
                return {}

            found = {}
            norm_to_orig = {self._normalize_qid(qid): str(qid) for qid in all_target_ids}
            for qid, box in data.items():
                orig_qid = norm_to_orig.get(self._normalize_qid(qid))
                if not orig_qid:
                    continue
                if isinstance(box, dict) and "box" in box:
                    box = box["box"]
                if isinstance(box, list) and len(box) == 4:
                    try:
                        ymin, xmin, ymax, xmax = [float(v) for v in box]
                    except (TypeError, ValueError):
                        continue
                    if any(v > 0 for v in (ymin, xmin, ymax, xmax)):
                        found[orig_qid] = {
                            "x0": (xmin / 1000.0) * width,
                            "y0": (ymin / 1000.0) * height,
                            "x1": (xmax / 1000.0) * width,
                            "y1": (ymax / 1000.0) * height,
                        }
            return found
        except Exception as e:
            print(f"Page-level bbox detection error on {image_path}: {e}")
            return {}

    def find_continuation_box(self, image_path: str, question_id: str, max_y_ratio: float = 1.0):
        """Focused Gemini call to locate unheaded continuation text at the top of a page."""
        try:
            img = PIL.Image.open(image_path)
            width, height = img.size
            limit_pct = max(10, min(100, int(max_y_ratio * 100)))
            prompt = f"""Question {question_id} started on the previous page and continues at the TOP of this page WITHOUT a question number header.
Look only in the top {limit_pct}% of this page (above any new question header).
Return ONLY valid JSON with the tight bounding box [ymin, xmin, ymax, xmax] (0 to 1000) of that continued answer text:
{{"box": [ymin, xmin, ymax, xmax]}}
If there is no continued answer text at the top of this page, return {{"box": []}}."""
            response = self._generate_with_retry([prompt, img])
            data = self._parse_json(response.text)
            box = data.get("box") if isinstance(data, dict) else None
            if isinstance(box, list) and len(box) == 4:
                ymin, xmin, ymax, xmax = [float(v) for v in box]
                if any(v > 0 for v in (ymin, xmin, ymax, xmax)):
                    return {
                        "x0": (xmin / 1000.0) * width,
                        "y0": (ymin / 1000.0) * height,
                        "x1": (xmax / 1000.0) * width,
                        "y1": (ymax / 1000.0) * height,
                    }
            return None
        except Exception as e:
            print(f"Continuation bbox error for Q{question_id} on {image_path}: {e}")
            return None

    def extract_questions_from_image(self, image_path: str):
        """AI Fallback: Extracts all questions and bounding boxes directly from a scanned image."""
        try:
            img = PIL.Image.open(image_path)
            width, height = img.size
            prompt = """Extract all questions from this exam paper image.
Return ONLY a valid JSON array of objects:
[
    {
        "id": "<question_number, e.g. 1 or 2a>",
        "text": "<full text of the question>",
        "marks": <number, deduce the maximum marks from the text or section headers (e.g., MCQs are 1, Long answers 8)>,
        "box": [ymin, xmin, ymax, xmax]
    }
]
Extract only the actual numbered questions, using surrounding context to determine their marks."""
            response = self._generate_with_retry([prompt, img])
            data = self._parse_json(response.text)
            questions = []
            for q in data:
                box = q.get("box")
                if box and len(box) == 4:
                    try:
                        ymin, xmin, ymax, xmax = [float(v) for v in box]
                    except (TypeError, ValueError):
                        continue
                    questions.append({
                        "id": str(q.get("id")),
                        "text": q.get("text", ""),
                        "marks": int(q.get("marks", 2)),
                        "bbox": {
                            "x0": (xmin / 1000.0) * width,
                            "y0": (ymin / 1000.0) * height,
                            "x1": (xmax / 1000.0) * width,
                            "y1": (ymax / 1000.0) * height
                        }
                    })
            return questions
        except Exception as e:
            print(f"Gemini Question Extraction Error: {e}")
            return []


gemini_service = GeminiService()
