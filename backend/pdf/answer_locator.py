import re
from backend.pdf.bounding_box import expand_bbox

class AnswerLocator:
    def __init__(self):
        # Match "Ans 1", "Q.2", or standalone "14.", "14)" at the beginning of a line
        # Added common OCR misspellings for 'Ans' (ana, ams, an, as, ons)
        self.line_pattern = re.compile(r'^\s*(?:ans|ana|ams|an|as|ons|answer|q|q\.)\s*[\.\-:]?\s*(\d+)|^\s*(\d+)\s*[\.\)\]\-:]', re.IGNORECASE)

    def locate_answers(self, ocr_data, questions, ongoing_q_id=None):
        mapped_answers = {}
        if not ocr_data or 'text' not in ocr_data:
            return mapped_answers, ongoing_q_id
        n_boxes = len(ocr_data['text'])
        
        current_q_id = ongoing_q_id
        current_bbox = None
        
        # Group boxes by line
        lines = {}
        for i in range(n_boxes):
            if int(ocr_data['conf'][i]) > 30:
                text = ocr_data['text'][i].strip()
                if not text:
                    continue
                    
                line_key = (ocr_data['block_num'][i], ocr_data['par_num'][i], ocr_data['line_num'][i])
                if line_key not in lines:
                    lines[line_key] = {"text": "", "box": None, "words": []}
                
                lines[line_key]["text"] += text + " "
                lines[line_key]["words"].append(i)
                
                word_box = {
                    "x0": ocr_data['left'][i],
                    "y0": ocr_data['top'][i],
                    "x1": ocr_data['left'][i] + ocr_data['width'][i],
                    "y1": ocr_data['top'][i] + ocr_data['height'][i]
                }
                if not lines[line_key]["box"]:
                    lines[line_key]["box"] = word_box
                else:
                    lines[line_key]["box"] = expand_bbox(lines[line_key]["box"], word_box)
                    
        # Sort lines by their vertical position (y0) to ensure top-to-bottom processing
        sorted_lines = sorted(lines.values(), key=lambda x: x["box"]["y0"])
        
        # Process line by line
        for line_data in sorted_lines:
            line_text = line_data["text"].strip()
            match = self.line_pattern.match(line_text)
            
            if match:
                potential_id = (match.group(1) or match.group(2)).strip()
                matched_q = next((q for q in questions if q['id'] == potential_id), None)
                
                if matched_q:
                    # Save previous answer region
                    if current_q_id and current_bbox:
                        mapped_answers[current_q_id] = current_bbox
                        
                    current_q_id = potential_id
                    current_bbox = line_data["box"]
                    continue
                else:
                    # Not a valid question number, treat as normal text
                    pass
            
            # If no match or not a valid question, expand the current bounding box
            if current_q_id:
                if not current_bbox:
                    current_bbox = line_data["box"]
                else:
                    current_bbox = expand_bbox(current_bbox, line_data["box"])
                    
        if current_q_id and current_bbox:
            mapped_answers[current_q_id] = current_bbox
            
        return mapped_answers, current_q_id

answer_locator = AnswerLocator()
