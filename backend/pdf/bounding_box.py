def expand_bbox(current_bbox, new_box):
    """
    Expands the current bounding box to include the new box.
    Expects dictionaries with x0, y0, x1, y1.
    """
    if not current_bbox:
        return new_box.copy()
        
    return {
        "x0": min(current_bbox["x0"], new_box["x0"]),
        "y0": min(current_bbox["y0"], new_box["y0"]),
        "x1": max(current_bbox["x1"], new_box["x1"]),
        "y1": max(current_bbox["y1"], new_box["y1"])
    }


