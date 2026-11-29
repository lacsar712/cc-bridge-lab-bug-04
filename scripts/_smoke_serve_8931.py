import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("数据目录", "/tmp/pfp_smoke/data")
os.environ.setdefault("夹具目录", str(Path(__file__).resolve().parent.parent / "fixtures"))
os.environ.setdefault("端口", "8931")

from app.main import main  # noqa: E402

if __name__ == "__main__":
    main()
