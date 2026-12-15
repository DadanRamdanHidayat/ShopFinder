import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if getattr(sys, "frozen", False):
    ROOT = os.path.dirname(sys.executable)
DATA = os.path.join(ROOT, "data")
BRONZE = os.path.join(DATA, "bronze")
SILVER = os.path.join(DATA, "silver")
GOLD_DB = os.path.join(DATA, "gold", "gold.db")
