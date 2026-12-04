#!/usr/bin/env python3
"""Batch / folder-watch inference for a locally trained Ultralytics YOLO model."""
import argparse
import csv
import hashlib
import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff', '.webp'}


def resolved_path(value, base):
    p = Path(value).expanduser()
    return (p if p.is_absolute() else base / p).resolve()


def atomic_json(path, data):
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding='utf-8')
    tmp.replace(path)


def read_manifest(path):
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('manifest is not a JSON object')
        return data
    except (OSError, ValueError) as exc:
        raise RuntimeError(f'Cannot read {path}: {exc}; back it up or repair it before continuing') from exc


def as_name(names, class_id):
    return str(names[class_id] if isinstance(names, (list, tuple)) else names.get(class_id, class_id))


def write_summary(path, manifest):
    fields = ['image', 'detections', 'class_counts', 'annotated_image', 'detections_json', 'processed_at']
    temp = path.with_name(path.name + '.tmp')
    with temp.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for image, entry in sorted(manifest.items()):
            if 'detections' not in entry:
                continue
            w.writerow({
                'image': image,
                'detections': entry['detections'],
                'class_counts': json.dumps(entry.get('class_counts', {}), sort_keys=True),
                'annotated_image': entry.get('annotated_image', ''),
                'detections_json': entry.get('detections_json', ''),
                'processed_at': entry.get('processed_at', ''),
            })
    temp.replace(path)


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config', default=str(Path(__file__).resolve().parents[1] / 'config.json'))
    p.add_argument('--model')
    p.add_argument('--input-dir')
    p.add_argument('--output-dir')
    p.add_argument('--conf', type=float)
    p.add_argument('--imgsz', type=int)
    p.add_argument('--device', help='auto, cpu, 0, 1, ...')
    p.add_argument('--all', action='store_true', help='Reprocess even unchanged images')
    p.add_argument('--watch', action='store_true', help='Poll for images until stopped')
    p.add_argument('--interval', type=float, default=5, help='Polling interval in seconds')
    return p.parse_args()


def main():
    args = parse_args()
    config_path = Path(args.config).expanduser().resolve()
    if not config_path.is_file():
        raise FileNotFoundError(f'Missing configuration file: {config_path}')
    cfg = json.loads(config_path.read_text(encoding='utf-8'))
    base = config_path.parent
    model_path = resolved_path(args.model or cfg['model'], base)
    input_dir = resolved_path(args.input_dir or cfg['input_dir'], base)
    output_dir = resolved_path(args.output_dir or cfg['output_dir'], base)
    conf = args.conf if args.conf is not None else float(cfg.get('confidence', 0.25))
    imgsz = args.imgsz if args.imgsz is not None else int(cfg.get('image_size', 1280))
    device = args.device or str(cfg.get('device', 'auto'))
    if not 0 <= conf <= 1:
        raise ValueError('--conf must be between 0 and 1')
    if imgsz <= 0 or args.interval <= 0:
        raise ValueError('Image size and watch interval must be positive')
    if not model_path.is_file():
        raise FileNotFoundError(f'YOLO weights not found: {model_path}. Set "model" in config.json to your best.pt.')
    if not input_dir.is_dir():
        raise FileNotFoundError(f'Input folder not found: {input_dir}. Create it and place aerial photos inside.')
    if input_dir == output_dir or input_dir in output_dir.parents or output_dir in input_dir.parents:
        raise ValueError('Input and output folders must be separate and not nested to avoid reprocessing saved results.')
    try:
        from ultralytics import YOLO
        import cv2
    except ImportError as exc:
        raise RuntimeError('Missing package. In your YOLO Python environment run: python -m pip install ultralytics') from exc
    model = YOLO(str(model_path))
    output_dir.mkdir(parents=True, exist_ok=True)
    ann_dir = output_dir / 'annotated'
    det_dir = output_dir / 'detections'
    ann_dir.mkdir(exist_ok=True)
    det_dir.mkdir(exist_ok=True)
    manifest_path = output_dir / 'processed.json'
    manifest = read_manifest(manifest_path)
    summary_path = output_dir / 'summary.csv'
    print(f'Model: {model_path}\nInput: {input_dir}\nOutput: {output_dir}', flush=True)

    def scan():
        counters = Counter()
        errors = []
        per_image = []
        for src in sorted(input_dir.rglob('*')):
            if not src.is_file() or src.suffix.lower() not in IMAGE_EXTS:
                continue
            try:
                stat1 = src.stat()
                if stat1.st_size == 0:
                    counters['not_ready'] += 1
                    continue
                # Avoid processing a file that is still being copied into the folder.
                if time.time() - stat1.st_mtime < 2:
                    counters['not_ready'] += 1
                    continue
                key = str(src.resolve())
                fingerprint = [stat1.st_size, stat1.st_mtime_ns]
                if not args.all and manifest.get(key, {}).get('fingerprint') == fingerprint:
                    counters['skipped_unchanged'] += 1
                    continue
                stat2 = src.stat()
                if (stat1.st_size, stat1.st_mtime_ns) != (stat2.st_size, stat2.st_mtime_ns):
                    counters['not_ready'] += 1
                    continue
                kwargs = {'source': str(src), 'conf': conf, 'imgsz': imgsz, 'verbose': False}
                if device != 'auto':
                    kwargs['device'] = device
                result = model.predict(**kwargs)[0]
                boxes = []
                counts = Counter()
                if result.boxes is not None:
                    for box in result.boxes:
                        class_id = int(box.cls.item())
                        name = as_name(result.names, class_id)
                        counts[name] += 1
                        boxes.append({
                            'class_id': class_id,
                            'class_name': name,
                            'confidence': round(float(box.conf.item()), 6),
                            'xyxy_pixels': [round(float(x), 2) for x in box.xyxy[0].tolist()],
                        })
                stable_name = src.stem[:65] + '_' + hashlib.sha256(key.encode('utf-8')).hexdigest()[:12]
                annotation = ann_dir / (stable_name + '.jpg')
                detection_file = det_dir / (stable_name + '.json')
                if not cv2.imwrite(str(annotation), result.plot()):
                    raise OSError(f'Could not save annotated image: {annotation}')
                now = datetime.now(timezone.utc).isoformat()
                atomic_json(detection_file, {
                    'image': key, 'model': str(model_path), 'processed_at': now,
                    'confidence_threshold': conf, 'detections': boxes,
                    'class_counts': dict(counts), 'total_detections': len(boxes),
                })
                manifest[key] = {
                    'fingerprint': fingerprint, 'detections': len(boxes),
                    'class_counts': dict(counts), 'annotated_image': str(annotation),
                    'detections_json': str(detection_file), 'processed_at': now,
                }
                atomic_json(manifest_path, manifest)
                counters['processed'] += 1
                counters['detections'] += len(boxes)
                per_image.append({'image': key, 'detections': len(boxes), 'class_counts': dict(counts)})
                print(f'Processed: {src.name} -> {len(boxes)} detection(s)', flush=True)
            except Exception as exc:
                counters['errors'] += 1
                errors.append({'image': str(src), 'error': str(exc)})
                print(f'ERROR {src}: {exc}', file=sys.stderr, flush=True)
        write_summary(summary_path, manifest)
        report = {
            'processed': counters['processed'],
            'new_detections': counters['detections'],
            'skipped_unchanged': counters['skipped_unchanged'],
            'not_ready': counters['not_ready'],
            'errors': errors,
            'summary_csv': str(summary_path),
            'per_image': per_image,
        }
        print('SCAN_REPORT_JSON=' + json.dumps(report), flush=True)
        return counters['errors']

    if not args.watch:
        return 1 if scan() else 0
    print(f'Watching folder every {args.interval:g} seconds. Press Ctrl+C to stop.', flush=True)
    try:
        while True:
            scan()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print('Watcher stopped.', flush=True)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, FileNotFoundError, OSError, json.JSONDecodeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        sys.exit(2)
