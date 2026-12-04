# Output contract

The runner prints one line prefixed `SCAN_REPORT_JSON=` containing a JSON object:

- `processed`: number of newly processed images this run
- `new_detections`: number of predicted boxes in newly processed images
- `skipped_unchanged`: images skipped based on saved fingerprints
- `not_ready`: new images still being copied or empty
- `errors`: list of image and exception messages
- `summary_csv`: local results table path
- `per_image`: list of `{image, detections, class_counts}`

This output does **not** establish precision, recall, true herd size, or unique IDs. Manual labels are needed to assess detection accuracy. Run status is separate from visual correctness. The assistant must not equate `processed=0` with no cows.
