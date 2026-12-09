import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# tests/manual/ 为真机/手工脚本，pytest 不采集
collect_ignore = ["manual"]
