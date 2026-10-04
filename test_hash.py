import json
from evidence_bundle import HashBundle

h = json.load(open('evidence_bundle_demo/hashes.json'))
print('keys:', list(h.keys()))
hb = HashBundle(**h)
print('OK:', hb)