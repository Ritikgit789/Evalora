import fitz
import os
from pdf.question_parser import question_parser
from pdf.answer_locator import answer_locator

def test_question_parser(pdf_path, output_img_path):
    print(f"\n--- Testing Question Parser on {pdf_path} ---")
    if not os.path.exists(pdf_path):
        print(f"Error: Please place a test question paper at {pdf_path}")
        return

    # Extract questions
    questions = question_parser.parse_pdf(pdf_path)
    print(f"Extracted {len(questions)} questions:")
    for q in questions:
        print(f"  Q{q['id']}: BBox {q['bbox']} (Page {q['page']})")
        
    # Visual Verification: Draw boxes on the PDF page and save as image
    doc = fitz.open(pdf_path)
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        # Draw red rectangles for questions on this page
        for q in questions:
            if q['page'] == page_num + 1:
                b = q['bbox']
                rect = fitz.Rect(b['x0'], b['y0'], b['x1'], b['y1'])
                page.draw_rect(rect, color=(1, 0, 0), width=1.5)
                
        # Save page as image
        pix = page.get_pixmap()
        out_path = f"{output_img_path}_page{page_num+1}.png"
        pix.save(out_path)
        print(f"Saved visual verification to: {out_path}")

def test_answer_locator_mock():
    print("\n--- Testing Answer Locator with Mock OCR Data ---")
    # Mock OCR data simulating 2 answers: "Ans 1: Hello" and "Ans 2: World"
    mock_ocr_data = {
        'text': ['Ans', '1.', 'The', 'mitochondria', 'Ans', '2', 'Gravity'],
        'conf': [90, 95, 99, 99, 92, 98, 99],
        'left': [10, 50, 10, 50, 10, 50, 10],
        'top':  [20, 20, 40, 40, 80, 80, 100],
        'width': [30, 20, 30, 80, 30, 20, 50],
        'height': [15, 15, 15, 15, 15, 15, 15]
    }
    
    mock_questions = [{'id': '1'}, {'id': '2'}]
    
    mapped = answer_locator.locate_answers(mock_ocr_data, mock_questions)
    for q_id, bbox in mapped.items():
        print(f"Mapped Answer for Q{q_id} to Box: {bbox}")
        
import argparse

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test Question Parser on a REAL PDF.")
    parser.add_argument("pdf_path", type=str, help="Path to the actual Question Paper PDF you want to test")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.pdf_path):
        print(f"ERROR: Could not find the PDF file at {args.pdf_path}")
        print("Please provide the exact path to your real exam paper PDF.")
        exit(1)
        
    print(f"Running extraction on real PDF: {args.pdf_path}")
    test_question_parser(args.pdf_path, "real_test_output")
    
    # We can also still run the mock OCR test just to show it works, 
    # but the focus is on the real PDF extraction now.
    test_answer_locator_mock()
