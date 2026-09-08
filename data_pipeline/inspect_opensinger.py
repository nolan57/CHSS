"""Inspect OpenSinger manifest - v2."""
import json, os
mp = r"D:\Docs\SS\DSS_project\data_pipeline\data02_out_opensinger\manifests\batch_opensinger_full.json"
with open(mp, encoding='utf-8') as f:
    data = json.load(f)
print(f'Type: {type(data).__name__}, length: {len(data)}')
if isinstance(data, dict):
    print('Top-level keys:', list(data.keys()))
    for k, v in list(data.items())[:3]:
        print(f'  {k}: {type(v).__name__} len={len(v) if hasattr(v,"__len__") else "?"}')
elif isinstance(data, list):
    if data:
        print('Item[0] type:', type(data[0]).__name__)
        if isinstance(data[0], dict):
            print('Item[0] keys:', list(data[0].keys()))
            print('Item[0]:', json.dumps(data[0], ensure_ascii=False)[:200])
