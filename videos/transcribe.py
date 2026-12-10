# Transcreve os áudios com tempo por palavra -> audio/<ID>.words.json
import json, sys, subprocess
import numpy as np
def load(p):
    raw = subprocess.run(["ffmpeg","-v","error","-i",p,"-f","s16le","-ac","1","-ar","16000","-"],capture_output=True,check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32)/32768
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8")
for vid in sys.argv[1:]:
    segs, _ = m.transcribe(load(f"audio/{vid}.mp3"), language="pt", word_timestamps=True, beam_size=5)
    words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)} for s in segs for w in s.words]
    json.dump(words, open(f"audio/{vid}.words.json", "w"), ensure_ascii=False)
    print(f"== {vid}:", " ".join(w["w"] for w in words))
