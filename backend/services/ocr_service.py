import pytesseract
from PIL import Image
import os

class OCRService:
    def __init__(self):
        # Deployment-friendly Tesseract config
        tess_path = os.environ.get("TESSERACT_CMD_PATH")
        if tess_path:
            pytesseract.pytesseract.tesseract_cmd = tess_path
        elif os.name == 'nt':
            # Windows local fallback (User installed directly in D:\veda)
            local_win_path = r'D:/veda/tesseract.exe'
            if os.path.exists(local_win_path):
                pytesseract.pytesseract.tesseract_cmd = local_win_path

    def extract_data_with_boxes(self, image_path: str) -> dict:
        """
        Returns a dictionary of OCR data including bounding boxes.
        Returns empty dict if Tesseract is not installed.
        """
        try:
            img = Image.open(image_path)
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            return data
        except pytesseract.pytesseract.TesseractNotFoundError:
            print("WARNING: Tesseract not found. App will gracefully fallback to Gemini API.")
            return {}
        except Exception as e:
            print(f"OCR Exception: {str(e)}")
            return {}

ocr_service = OCRService()
