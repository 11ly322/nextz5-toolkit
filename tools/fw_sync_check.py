# -*- coding: utf-8 -*-
"""Compare the toolkit's synced upstream tag with the latest nextz5-fw tag."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / 'firmware-manifest.json'


def current_tags():
    data = json.loads(MANIFEST.read_text(encoding='utf-8'))
    tags = sorted({str(p.get('upstream_tag')) for p in data['profiles'] if p.get('upstream_tag')})
    return tags


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--latest', required=True, help='latest nextz5-fw release tag')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    tags = current_tags()
    synced = tags[-1] if tags else None
    stale = args.latest not in tags
    result = {
        'latest': args.latest,
        'synced': tags,
        'stale': stale,
        'message': ('上游已发布 %s，工具同步到 %s' % (args.latest, ', '.join(tags)))
                   if stale else '已同步到 %s' % args.latest,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(result['message'])
    return 1 if stale else 0


if __name__ == '__main__':
    sys.exit(main())
