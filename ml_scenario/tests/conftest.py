import sys
from pathlib import Path

# để "import ml_scenario" chạy được khi gọi pytest từ bất kỳ đâu
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
