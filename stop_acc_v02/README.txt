Cantonese stop acceptance v0.2 — stimulus package

native_verify.html  BLOCKING gate: a Cantonese native speaker must
                    verify the 6 labels before any formal test.
A/sheet.html        diagnostic (2AFC aspiration / 3AFC place)
B1/sheet.html       main acceptance: aspiration minimal pairs
B2/sheet.html       main acceptance: place contrasts
C/sheet.html        attention checks (pure tones)
B3                  DEFERRED (needs sentence-level sequencing)

If the browser blocks local file audio, serve over HTTP:
  cd stop_acc_v02 && python -m http.server 8000
  open http://127.0.0.1:8000/native_verify.html
