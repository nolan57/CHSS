"""Verify full AVID corpus."""
import wave, os, json, sys

target = {'1','9','10','11','12','13','14','15','16','17','19','20','23','24','25','26','29','31','33'}
results = []
for spk in sorted(target, key=lambda x: int(x)):
    found = None
    for fn in sorted(os.listdir('.')):
        if fn.startswith(f'avid_Spk{spk}_') and fn.endswith('.wav'):
            found = fn; break
    if found:
        try:
            with wave.open(found,'rb') as w:
                dur = w.getnframes()/w.getframerate()
                valid = 'OK'
        except: valid = 'CORRUPTED'
        sz = round(os.path.getsize(found)/1e6, 1)
        results.append({'spk': spk, 'file': found, 'size_mb': sz, 'dur_sec': round(dur,1), 'status': valid})
    else:
        results.append({'spk': spk, 'status': 'MISSING'})
ok = [r for r in results if r.get('status')=='OK']
print(f'AVID corpus summary: {len(ok)}/{len(results)} speakers complete')
print(f'Total size: {sum(r["size_mb"] for r in ok):.1f} MB')
print()
for r in results: 
    s = r['status']
    sz = r.get('size_mb','--')
    dur = r.get('dur_sec','--')
    fn = r.get('file','')
    print(f'  Spk{r["spk"]:>2}: {s:8} {sz:>6} MB  {dur:>7}s  {fn}')

# Save result
with open('avid_corpus_final.json','w', encoding='utf-8') as f:
    json.dump({'speakers': results, 'total_mb': round(sum(r['size_mb'] for r in ok),1), 'count': len(ok)}, f, indent=2, ensure_ascii=False)
print('\nSaved: avid_corpus_final.json')
