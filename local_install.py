"""将 dist 中构建的 HDpip wheel 安装到当前 Python 环境。"""

import pathlib
import subprocess
import sys

base_dir = pathlib.Path(__file__).resolve().parent

def main() -> int:
    """
    安装唯一的本地 wheel，并返回 pip 的退出码。
    """

    wheels = sorted((base_dir / "dist").glob("hdpip-*.whl"))
    if len(wheels) != 1:
        print("dist 中应有且仅有一个 HDpip wheel，请先运行 python dist.py。", file = sys.stderr)
        return 1
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", "--force-reinstall", str(wheels[0])], 
        check = False, 
    )
    return result.returncode

if __name__ == "__main__":
    raise SystemExit(main())
