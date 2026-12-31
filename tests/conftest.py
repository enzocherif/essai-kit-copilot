"""Les programmes lances par les tests ecrivent en UTF-8, comme les tests les lisent, meme sous Windows."""
import os

os.environ["PYTHONUTF8"] = "1"
for name, folder in (("RUSTUP_HOME", ".rustup"), ("CARGO_HOME", ".cargo")):  # test_hooks.py change de dossier personnel, et Rust y range ses outils
    if os.path.isdir(os.path.expanduser("~/" + folder)):
        os.environ.setdefault(name, os.path.expanduser("~/" + folder))
