import sys
from pathlib import Path

# để "import scenario_v2" chạy được khi gọi pytest từ bất kỳ đâu
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
