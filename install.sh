#!/bin/bash
# SACC (Stand Alone Camera Controller) — Mac インストールスクリプト
# 使用方法: curl -fsSL https://raw.githubusercontent.com/akemeow/SACC/main/install.sh | bash

set -e

REPO="https://raw.githubusercontent.com/akemeow/SACC/main"
INSTALL_DIR="$HOME/SACC"

echo ""
echo "=================================="
echo "  SACC - Stand Alone Camera Controller"
echo "=================================="
echo ""

# 1. Homebrew確認
echo "[1/4] Homebrew を確認中..."
if ! command -v brew &>/dev/null; then
    echo "  Homebrew をインストールします..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
echo "  OK: Homebrew"

# 2. Python 3.12確認
echo "[2/4] Python 3.12 を確認中..."
if ! command -v python3.12 &>/dev/null; then
    echo "  Python 3.12 をインストールします..."
    brew install python@3.12
fi
echo "  OK: Python 3.12"

# 3. ffmpeg-full確認（SRT対応）
echo "[3/4] ffmpeg-full (SRT対応) を確認中..."
FFPLAY_PATH="/opt/homebrew/Cellar/ffmpeg-full/8.1/bin/ffplay"
if [ ! -f "$FFPLAY_PATH" ]; then
    echo "  ffmpeg-full をインストールします（時間がかかります）..."
    brew install ffmpeg-full
fi
echo "  OK: ffmpeg-full"

# 4. SACCインストール
echo "[4/4] SACC をインストール中..."
mkdir -p "$INSTALL_DIR"

curl -fsSL "$REPO/pi_camera_controller.py" -o "$INSTALL_DIR/pi_camera_controller.py"
curl -fsSL "$REPO/pi_camera_server.py"     -o "$INSTALL_DIR/pi_camera_server.py"
curl -fsSL "$REPO/setup_pi.sh"             -o "$INSTALL_DIR/setup_pi.sh"
chmod +x "$INSTALL_DIR/setup_pi.sh"

cd "$INSTALL_DIR"
python3.12 -m venv venv
source venv/bin/activate
pip install PyQt6 requests --quiet

cat > "$INSTALL_DIR/start.sh" << 'STARTEOF'
#!/bin/bash
cd "$(dirname "$0")"
source venv/bin/activate
python pi_camera_controller.py
STARTEOF
chmod +x "$INSTALL_DIR/start.sh"

echo ""
echo "=================================="
echo "  インストール完了！"
echo "=================================="
echo ""
echo "起動方法:"
echo "  bash ~/SACC/start.sh"
echo ""
echo "Raspberry Pi セットアップ:"
echo "  scp ~/SACC/pi_camera_server.py pi@<PiのIP>:~/"
echo "  scp ~/SACC/setup_pi.sh pi@<PiのIP>:~/"
echo "  ssh pi@<PiのIP> 'bash setup_pi.sh'"
echo ""
