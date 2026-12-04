---
name: cow-aerial-detection-summary
description: Summarize aerial cow YOLO detection results from JSON files.
version: 1.0.0
author: Hermes Agent + User
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [aerial, cow-detection, yolo, data-summary, yolov8]
    homepage: null
    related_skills: []
---

# Cow Aerial Detection Summary

## When to Use

When reviewing previous aerial image detection results (JSON output from YOLO scans) without re-running.

## Procedure

1. **Verify result directory exists**: Confirm `C:/Users/REDACTED/Documents/CowDetection/results/detections/`. Use `/C:/Users/REDACTED/Documents/CowDetection/`; avoid `YOUR_USERNAME.Documents` typo.

2. **Count detection JSON files**: Execute `ls -la C:/Users/REDACTED/Documents/CowDetection/results/detections/*.json | wc -l`. Distinguish from trace files in `BAE554-Cow-Detection-Agent/traces/*.json` — those are session logs, not per-image results.

3. **Parse individual detections with confidence threshold 0.25**:
   ```python
   import os
   import json
   
   detections_dir = r"C:/Users/REDACTED/Documents/CowDetection/results/detections"
   for filename in os.listdir(detections_dir):
       if filename.endswith('.json'):
           filepath = os.path.join(detections_dir, filename)
           with open(filepath, 'r') as f:
               data = json.load(f)
           image_name = filename[:-5]  # Strip .json
           cow_count = data.get('total_detections', 0)
   ```

4. **Verify scan dates match user expectation** (e.g., December 2) by reading `processed_at` from each JSON. If the actual date doesn't match the requested date, report: "No scans found for [date]" and halt.

**Pitfalls:**

- Trace files (`traces/*.json`) lack `total_detections` field; they are session logs, not detection results.
- Path `YOUR_USERNAME.Documents/CowDetection` fails — forward slashes (`/C:/Users/...`) or native paths only work.
- **No `cow_id` fields in detection JSONs** — bounding boxes only, so deduplication across images is impossible without IoU comparison.
- Only 2 detection JSON files existed Dec 2026 despite 16 trace records — do not confuse traces with detections.
- Maintain confidence threshold 0.25; model `best.pt`, image size 1280px.

**Output format:** Single block: total images, cows/image (min/max/avg), total cows; per-image breakdown with file name and count.