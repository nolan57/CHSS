import json
from evidence_bundle import EvidenceBundle

try:
    bundle = EvidenceBundle.from_dir('evidence_bundle_demo')
    print('Bundle loaded successfully!')
    print('Manifest:', bundle.manifest.bundle_id)
except Exception as e:
    print('Error:', e)
    import traceback
    traceback.print_exc()