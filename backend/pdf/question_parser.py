import re
import fitz # PyMuPDF
import os

class QuestionParser:
    def __init__(self):
        # Matches "1.", "Q2.", "11(a)", "11 a.", or "1 \n" (for table cells extracted by PyMuPDF)
        # Also matches 'S \n' and '1S \n' which are common OCR misreads for 5 and 15
        self.q_pattern = re.compile(r'^(Q?\s*\d+[\.\)]|Q?\s*\d+\s*\n|S\s*\n|1S\s*\n|\([a-z]\)|[a-z]\))', re.IGNORECASE)

    def parse_pdf(self, pdf_path: str):
        """
        Extracts questions and their bounding boxes from a PDF.
        """
        if not os.path.exists(pdf_path):
            raise FileNotFoundError(f"PDF not found at {pdf_path}")
            
        questions = []
        print(f"Parsing PDF: {os.path.abspath(pdf_path)}")
        doc = fitz.open(pdf_path)
        print(f"Number of pages: {len(doc)}")
        
        current_question = None
        current_marks = 2 # Default fallback
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            blocks = page.get_text("blocks")
            print(f"Page {page_num + 1}: Found {len(blocks)} blocks")
            
            # Pre-scan the page for standalone right-aligned marks (like "4" or "[4]")
            # If needed, we can map blocks by Y-coordinate. For now, rely on headers and inline text.
            
            for b in blocks:
                if b[6] == 0: # text block
                    text = b[4].strip()
                    if not text:
                        continue
                        
                    # Stop parsing if we reach the Answer Key section
                    if "ANSWER KEY" in text.upper():
                        print("Found 'ANSWER KEY' marker. Stopping question extraction.")
                        if current_question:
                            questions.append(current_question)
                            current_question = None
                        return questions, page_num
                    
                    # Try to parse marks from headers (e.g. "x 4 Marks each", "Each question carries 2 marks")
                    marks_match_1 = re.search(r'(?:x|×|\*)\s*(\d+).*?each', text, re.IGNORECASE)
                    marks_match_2 = re.search(r'each.*?(?:carries|has|of)?.*?(\d+)\s*m[a-z]*rks?', text, re.IGNORECASE)
                    
                    if marks_match_1:
                        current_marks = int(marks_match_1.group(1))
                    elif marks_match_2:
                        current_marks = int(marks_match_2.group(1))
                        
                    # Check if block starts with a question number
                    if self.q_pattern.match(text):
                        if current_question:
                            questions.append(current_question)
                            
                        # Start new question
                        match = self.q_pattern.match(text)
                        q_num = match.group(0)
                        
                        clean_id = q_num.strip(' .()Q\n')
                        if clean_id == 'S': clean_id = '5'
                        if clean_id == '1S': clean_id = '15'
                        
                        # Check for inline marks at the end of the text like "[4]" or "(4)"
                        inline_marks = current_marks
                        inline_match = re.search(r'[\(\[](\d+)[\)\]]\s*$', text)
                        if inline_match:
                            inline_marks = int(inline_match.group(1))
                            
                        current_question = {
                            "id": clean_id,
                            "text": text,
                            "marks": inline_marks,
                            "page": page_num + 1,
                            "bbox": {
                                "x0": b[0], "y0": b[1], "x1": b[2], "y1": b[3]
                            }
                        }
                    elif current_question:
                        # Append text to current question
                        current_question["text"] += "\n" + text
                        # Expand bounding box
                        current_question["bbox"]["x1"] = max(current_question["bbox"]["x1"], b[2])
                        current_question["bbox"]["y1"] = max(current_question["bbox"]["y1"], b[3])
                        
        if current_question:
            print("Finished parsing, appending last question.")
            questions.append(current_question)
            
        return questions, len(doc)

question_parser = QuestionParser()
