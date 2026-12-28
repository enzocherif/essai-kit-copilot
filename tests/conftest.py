"""Les programmes lances par les tests ecrivent en UTF-8, comme les tests les lisent, meme sous Windows."""
import os

os.environ["PYTHONUTF8"] = "1"
