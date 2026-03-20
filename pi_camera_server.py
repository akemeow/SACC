#!/usr/bin/env python3
"""
Raspberry Pi Camera Server（SRT版）
UVCカメラ（Meet SE / Arducam）制御用 Flask API サーバー
Pi = SRT Listener、Mac = SRT Caller
"""

import subprocess
import threading
import logging
import signal
import sys
import shlex
from flask import Flask, jsonify, request

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)

app = Flask(__name__)

CONFIG = {
    "device":       "/dev/video0",
    "resolution":   "1920x1080",
    "fps":          25,
    "zoom":         1.0,
    "srt_port":     50050,
    "srt_latency":  80,
    "bitrate":      8000,
    "mac_ip":       "192.168.10.101",
    "flask_port":   5000,
    "stream_mode":  "srt",   # "srt" or "rtsp"
    "rtsp_port":    8554,
    "rtsp_path":    "camera",
}

stream_proc   = None
mediamtx_proc = None
stream_lock   = threading.Lock()

def ok(msg="OK", **kwargs):
    return jsonify({"status": "ok", "message": msg, **kwargs})

def err(msg, code=500):
    return jsonify({"status": "error", "message": msg}), code

def parse_resolution(res_str):
    try:
        w, h = res_str.lower().split("x")
        return int(w), int(h)
    except Exception:
        return None, None

def build_ffmpeg_cmd():
    width, height = parse_resolution(CONFIG["resolution"])
    fps     = CONFIG["fps"]
    zoom    = CONFIG["zoom"]
    device  = CONFIG["device"]
    port    = CONFIG["srt_port"]
    latency = CONFIG["srt_latency"]
    bitrate = CONFIG["bitrate"]

    vf_filters = []
    if zoom > 1.0:
        cw = int(width / zoom)
        ch = int(height / zoom)
        cx = (width  - cw) // 2
        cy = (height - ch) // 2
        vf_filters.append(f"crop={cw}:{ch}:{cx}:{cy},scale={width}:{height}")
    vf_filters.append("transpose=2,transpose=2")
    vf = ",".join(vf_filters)

    srt_url = f"srt://0.0.0.0:{port}?mode=listener&latency={latency}&listen_timeout=-1"

    cmd = [
        "ffmpeg", "-y",
        "-f", "v4l2",
        "-input_format", "mjpeg",
        "-video_size", f"{width}x{height}",
        "-framerate", str(fps),
        "-i", device,
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-tune", "zerolatency",
        "-x264-params", f"keyint={fps}:min-keyint={fps}:no-scenecut=1",
        "-b:v", f"{bitrate}k",
        "-bufsize", f"{bitrate // 4}k",
        "-f", "mpegts",
        srt_url
    ]
    return cmd

def build_ffmpeg_rtsp_cmd():
    width, height = parse_resolution(CONFIG["resolution"])
    fps     = CONFIG["fps"]
    zoom    = CONFIG["zoom"]
    device  = CONFIG["device"]
    bitrate = CONFIG["bitrate"]
    port    = CONFIG["rtsp_port"]
    path    = CONFIG["rtsp_path"]

    vf_filters = []
    if zoom > 1.0:
        cw = int(width / zoom)
        ch = int(height / zoom)
        cx = (width  - cw) // 2
        cy = (height - ch) // 2
        vf_filters.append(f"crop={cw}:{ch}:{cx}:{cy},scale={width}:{height}")
    vf_filters.append("transpose=2,transpose=2")
    vf = ",".join(vf_filters)

    cmd = [
        "ffmpeg", "-y",
        "-f", "v4l2",
        "-input_format", "mjpeg",
        "-video_size", f"{width}x{height}",
        "-framerate", str(fps),
        "-i", device,
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-tune", "zerolatency",
        "-x264-params", f"keyint={fps}:min-keyint={fps}:no-scenecut=1",
        "-b:v", f"{bitrate}k",
        "-bufsize", f"{bitrate // 4}k",
        "-f", "rtsp",
        f"rtsp://localhost:{port}/{path}"
    ]
    return cmd


def _find_mediamtx():
    import shutil
    return shutil.which("mediamtx") or "./mediamtx"


def _start_mediamtx():
    global mediamtx_proc
    if mediamtx_proc and mediamtx_proc.poll() is None:
        return
    binary = _find_mediamtx()
    log.info(f"mediamtx 起動: {binary}")
    mediamtx_proc = subprocess.Popen(
        [binary],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    import time
    time.sleep(1.5)
    log.info(f"mediamtx PID={mediamtx_proc.pid}")


def _stop_mediamtx():
    global mediamtx_proc
    if mediamtx_proc and mediamtx_proc.poll() is None:
        mediamtx_proc.terminate()
        try:
            mediamtx_proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            mediamtx_proc.kill()
        log.info("mediamtx 停止")
    mediamtx_proc = None


def _start_proc():
    global stream_proc
    if CONFIG["stream_mode"] == "rtsp":
        _start_mediamtx()
        cmd  = build_ffmpeg_rtsp_cmd()
        dest = f"rtsp://localhost:{CONFIG['rtsp_port']}/{CONFIG['rtsp_path']}"
    else:
        cmd  = build_ffmpeg_cmd()
        dest = f"srt://0.0.0.0:{CONFIG['srt_port']} (Listener)"
    log.info(f"起動: {' '.join(cmd)}")
    stream_proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE
    )
    log.info(f"ストリーム開始 PID={stream_proc.pid} mode={CONFIG['stream_mode']} → {dest}")

def _stop_proc():
    global stream_proc
    if stream_proc and stream_proc.poll() is None:
        stream_proc.terminate()
        try:
            stream_proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            stream_proc.kill()
        log.info("ストリーム停止")
    stream_proc = None
    if CONFIG["stream_mode"] == "rtsp":
        _stop_mediamtx()

def _is_streaming():
    return stream_proc is not None and stream_proc.poll() is None

def _restart_if_streaming():
    was = _is_streaming()
    if was:
        _stop_proc()
        _start_proc()
    return was

@app.route("/ping", methods=["GET"])
def ping():
    return ok("pong",
              device=CONFIG["device"],
              streaming=_is_streaming(),
              mode=CONFIG["stream_mode"],
              srt_port=CONFIG["srt_port"],
              rtsp_port=CONFIG["rtsp_port"])

@app.route("/status", methods=["GET"])
def status():
    mode = CONFIG["stream_mode"]
    if mode == "rtsp":
        stream_url = f"rtsp://<Pi-IP>:{CONFIG['rtsp_port']}/{CONFIG['rtsp_path']}"
    else:
        stream_url = f"srt://<Pi-IP>:{CONFIG['srt_port']}"
    return ok("status",
              streaming=_is_streaming(),
              mode=mode,
              stream_url=stream_url,
              config={k: v for k, v in CONFIG.items() if k != "flask_port"})

@app.route("/stream/start", methods=["POST"])
def stream_start():
    data = request.get_json(silent=True) or {}
    if "resolution" in data: CONFIG["resolution"] = data["resolution"]
    if "fps" in data: CONFIG["fps"] = int(data["fps"])
    if "bitrate" in data: CONFIG["bitrate"] = int(data["bitrate"])

    if not parse_resolution(CONFIG["resolution"])[0]:
        return err(f"不正な解像度: {CONFIG['resolution']}", 400)

    with stream_lock:
        if _is_streaming():
            return ok("既にストリーム中", streaming=True, srt_port=CONFIG["srt_port"])
        try:
            _start_proc()
        except FileNotFoundError:
            return err("ffmpeg が見つかりません")
        except Exception as e:
            return err(str(e))

    return ok("ストリーム開始", pid=stream_proc.pid, srt_port=CONFIG["srt_port"])

@app.route("/stream/stop", methods=["POST"])
def stream_stop():
    with stream_lock:
        if not _is_streaming():
            return ok("既に停止中", streaming=False)
        _stop_proc()
    return ok("ストリーム停止", streaming=False)

@app.route("/settings/resolution", methods=["POST"])
def set_resolution():
    data = request.get_json(silent=True) or {}
    res = data.get("resolution")
    if not res: return err("resolution が必要です", 400)
    if not parse_resolution(res)[0]: return err(f"不正な解像度: {res}", 400)
    with stream_lock:
        CONFIG["resolution"] = res
        try: restarted = _restart_if_streaming()
        except Exception as e: return err(str(e))
    log.info(f"解像度: {res}")
    return ok(f"解像度: {res}", resolution=res, restarted=restarted)

@app.route("/settings/fps", methods=["POST"])
def set_fps():
    data = request.get_json(silent=True) or {}
    fps = data.get("fps")
    if fps is None: return err("fps が必要です", 400)
    with stream_lock:
        CONFIG["fps"] = int(fps)
        try: restarted = _restart_if_streaming()
        except Exception as e: return err(str(e))
    log.info(f"FPS: {fps}")
    return ok(f"FPS: {fps}", fps=fps, restarted=restarted)

@app.route("/settings/zoom", methods=["POST"])
def set_zoom():
    data = request.get_json(silent=True) or {}
    zoom = max(1.0, min(4.0, float(data.get("zoom", 1.0))))
    with stream_lock:
        CONFIG["zoom"] = zoom
        try: restarted = _restart_if_streaming()
        except Exception as e: return err(str(e))
    log.info(f"ズーム: {zoom:.1f}×")
    return ok(f"ズーム: {zoom:.1f}×", zoom=zoom, restarted=restarted)

@app.route("/settings/bitrate", methods=["POST"])
def set_bitrate():
    data = request.get_json(silent=True) or {}
    bitrate = data.get("bitrate")
    if bitrate is None: return err("bitrate が必要です", 400)
    with stream_lock:
        CONFIG["bitrate"] = int(bitrate)
        try: restarted = _restart_if_streaming()
        except Exception as e: return err(str(e))
    log.info(f"ビットレート: {bitrate}kbps")
    return ok(f"ビットレート: {bitrate}kbps", bitrate=bitrate, restarted=restarted)

@app.route("/settings/mode", methods=["POST"])
def set_mode():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode")
    if mode not in ("srt", "rtsp"):
        return err("mode は 'srt' または 'rtsp' を指定してください", 400)
    with stream_lock:
        if _is_streaming():
            return err("ストリーム停止後にモードを変更してください", 400)
        CONFIG["stream_mode"] = mode
    log.info(f"モード変更: {mode}")
    return ok(f"モード: {mode.upper()}", mode=mode)


@app.route("/settings/latency", methods=["POST"])
def set_latency():
    data = request.get_json(silent=True) or {}
    latency = data.get("latency")
    if latency is None: return err("latency が必要です", 400)
    with stream_lock:
        CONFIG["srt_latency"] = int(latency)
        try: restarted = _restart_if_streaming()
        except Exception as e: return err(str(e))
    log.info(f"レイテンシ: {latency}ms")
    return ok(f"レイテンシ: {latency}ms", latency=latency, restarted=restarted)

@app.route("/settings/mac_ip", methods=["POST"])
def set_mac_ip():
    data = request.get_json(silent=True) or {}
    mac_ip = data.get("mac_ip")
    if not mac_ip: return err("mac_ip が必要です", 400)
    CONFIG["mac_ip"] = mac_ip
    log.info(f"Mac IP: {mac_ip}")
    return ok(f"Mac IP: {mac_ip}", mac_ip=mac_ip)

def shutdown(sig, frame):
    log.info("シャットダウン中...")
    with stream_lock:
        _stop_proc()
    sys.exit(0)

signal.signal(signal.SIGINT, shutdown)
signal.signal(signal.SIGTERM, shutdown)

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Pi Camera Server（SRT Listener）")
    p.add_argument("--device",   default="/dev/video0", help="カメラデバイス")
    p.add_argument("--port",     default=5000, type=int, help="Flask APIポート")
    p.add_argument("--srt-port", default=50050, type=int, help="SRT Listenerポート")
    args = p.parse_args()

    CONFIG["device"]     = args.device
    CONFIG["flask_port"] = args.port
    CONFIG["srt_port"]   = args.srt_port

    log.info("=" * 52)
    log.info("  Pi Camera Server — SRT Listener mode")
    log.info("=" * 52)
    log.info(f"  カメラ  : {CONFIG['device']}")
    log.info(f"  API     : http://0.0.0.0:{CONFIG['flask_port']}")
    log.info(f"  SRT     : srt://0.0.0.0:{CONFIG['srt_port']}?mode=listener")
    log.info("=" * 52)

    app.run(host="0.0.0.0", port=CONFIG["flask_port"], debug=False)
