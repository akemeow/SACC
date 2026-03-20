#!/bin/bash
# Raspberry Pi カメラサーバー セットアップスクリプト

echo "=== Pi Camera Server セットアップ ==="

# GStreamer インストール
echo "[1/3] GStreamer インストール中..."
sudo apt-get update -q
sudo apt-get install -y \
    python3-pip \
    python3-venv \
    gstreamer1.0-tools \
    gstreamer1.0-plugins-base \
    gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad \
    v4l-utils

# Python 仮想環境
echo "[2/3] Python 環境セットアップ中..."
python3 -m venv venv
source venv/bin/activate
pip install flask --quiet

# カメラ確認
echo "[3/3] カメラデバイス確認..."
v4l2-ctl --list-devices

echo ""
echo "=== セットアップ完了 ==="
echo ""
echo "起動コマンド:"
echo "  source venv/bin/activate"
echo "  python pi_camera_server.py --device /dev/video0 --port 5000"
echo ""
echo "複数カメラの場合:"
echo "  python pi_camera_server.py --device /dev/video0 --port 5000 &"
echo "  python pi_camera_server.py --device /dev/video2 --port 5001 &"
