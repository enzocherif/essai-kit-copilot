"""Recopie les resultats dans le journal de la machine : une seconde copie, si le fichier joint se perd."""
import base64, sys, zlib
from pathlib import Path

file = Path(sys.argv[1])
if file.exists():
    text = base64.b64encode(zlib.compress(file.read_bytes(), 9)).decode()
    print("\n".join("DONNEES " + text[i:i + 4000] for i in range(0, len(text), 4000)))
