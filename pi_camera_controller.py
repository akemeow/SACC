#!/usr/bin/env python3
"""
Raspberry Pi Camera Controller
Mac Silicon対応 PyQt6デスクトップアプリ
"""

import sys
import json
import socket
import subprocess
import requests
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QSlider, QLineEdit, QFrame,
    QGridLayout, QStatusBar, QSizePolicy, QSpacerItem, QScrollArea,
    QDialog, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QDialogButtonBox,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize
from PyQt6.QtGui import QFont, QColor, QPalette, QIcon, QFontDatabase

# ── 設定ファイル ─────────────────────────────────────────
CONFIG_PATH = Path.home() / ".pi_camera_controller.json"

DEFAULT_CONFIG: dict = {
    "mac_ip":      "192.168.10.101",
    "srt_port":    50050,
    "srt_latency": 80,
    "rtsp_port":   8554,
    "rtsp_path":   "camera",
    "cameras": [
        {"id": "ceiling", "name": "天井カメラ", "icon": "⬆",  "url": "http://192.168.10.102:5000"},
        {"id": "player1", "name": "手牌 P1",   "icon": "🀄", "url": "http://192.168.10.102:5000"},
        {"id": "player2", "name": "手牌 P2",   "icon": "🀄", "url": "http://192.168.10.102:5000"},
        {"id": "player3", "name": "手牌 P3",   "icon": "🀄", "url": "http://192.168.10.102:5000"},
        {"id": "player4", "name": "手牌 P4",   "icon": "🀄", "url": "http://192.168.10.102:5000"},
    ],
}


def load_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                data = json.load(f)
            cfg = dict(DEFAULT_CONFIG)
            cfg.update(data)
            return cfg
        except Exception:
            pass
    return dict(DEFAULT_CONFIG)


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def detect_local_ip(target_ip: str) -> str:
    """ターゲットIPへのルートに使うローカルIPを取得"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1)
        s.connect((target_ip, 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return ""


# 起動時設定ロード
_cfg            = load_config()
CAMERAS         = _cfg["cameras"]
SRT_LISTEN_PORT = _cfg["srt_port"]
SRT_LATENCY     = _cfg["srt_latency"]
MAC_IP          = _cfg["mac_ip"]
RTSP_PORT       = _cfg["rtsp_port"]
RTSP_PATH       = _cfg["rtsp_path"]

RESOLUTIONS = ["1920x1080", "3840x2160", "2560x1440", "1280x720", "640x480", "320x240"]

# ── カラーパレット ──────────────────────────────────────
C = {
    "bg":        "#0D0F14",
    "panel":     "#151820",
    "border":    "#1E2330",
    "accent":    "#00D4FF",
    "accent2":   "#FF6B35",
    "green":     "#00FF88",
    "red":       "#FF3B5C",
    "yellow":    "#FFD600",
    "text":      "#E8EDF5",
    "muted":     "#4A5168",
    "hover":     "#1A2035",
    "selected":  "#0A1628",
}

# ── スタイルシート ──────────────────────────────────────
STYLE = f"""
QMainWindow, QWidget {{
    background-color: {C['bg']};
    color: {C['text']};
    font-family: 'SF Pro Display', 'Helvetica Neue', sans-serif;
}}

QLabel {{
    color: {C['text']};
    background: transparent;
}}

/* アクションボタン */
QPushButton.action-btn {{
    background: transparent;
    border: 1.5px solid {C['border']};
    border-radius: 8px;
    color: {C['text']};
    font-size: 13px;
    font-weight: 600;
    padding: 10px 20px;
    min-height: 40px;
}}
QPushButton.action-btn:hover {{
    background: {C['hover']};
    border-color: {C['accent']};
    color: {C['accent']};
}}

/* Ping ボタン */
QPushButton.ping-btn {{
    background: transparent;
    border: 1.5px solid {C['accent']};
    border-radius: 8px;
    color: {C['accent']};
    font-size: 12px;
    font-weight: 600;
    padding: 8px 16px;
    min-height: 36px;
}}
QPushButton.ping-btn:hover {{
    background: rgba(0, 212, 255, 0.1);
}}

/* URL入力 */
QLineEdit {{
    background: {C['panel']};
    border: 1px solid {C['border']};
    border-radius: 8px;
    color: {C['text']};
    font-size: 13px;
    padding: 8px 12px;
    min-height: 36px;
    selection-background-color: {C['accent']};
}}
QLineEdit:focus {{
    border-color: {C['accent']};
}}

/* コンボボックス */
QComboBox {{
    background: {C['panel']};
    border: 1px solid {C['border']};
    border-radius: 8px;
    color: {C['text']};
    font-size: 13px;
    padding: 8px 12px;
    min-height: 36px;
    min-width: 140px;
}}
QComboBox:focus {{
    border-color: {C['accent']};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid {C['muted']};
    margin-right: 8px;
}}
QComboBox QAbstractItemView {{
    background: {C['panel']};
    border: 1px solid {C['border']};
    color: {C['text']};
    selection-background-color: {C['accent']};
    selection-color: {C['bg']};
}}

/* スライダー */
QSlider::groove:horizontal {{
    height: 4px;
    background: {C['border']};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {C['accent']};
    border: none;
    width: 18px;
    height: 18px;
    border-radius: 9px;
    margin: -7px 0;
}}
QSlider::sub-page:horizontal {{
    background: {C['accent']};
    border-radius: 2px;
}}

/* セパレーター */
QFrame[frameShape="4"] {{
    color: {C['border']};
    max-height: 1px;
}}

/* ステータスバー */
QStatusBar {{
    background: {C['panel']};
    color: {C['muted']};
    border-top: 1px solid {C['border']};
    font-size: 11px;
    padding: 4px 12px;
}}

/* スクロールバー */
QScrollBar:vertical {{
    background: {C['bg']};
    width: 6px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical {{
    background: {C['border']};
    border-radius: 3px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

/* テーブル */
QTableWidget {{
    background: {C['panel']};
    border: 1px solid {C['border']};
    border-radius: 6px;
    gridline-color: {C['border']};
    color: {C['text']};
    font-size: 12px;
}}
QTableWidget::item {{
    padding: 6px 8px;
    border: none;
}}
QTableWidget::item:selected {{
    background: {C['selected']};
    color: {C['accent']};
}}
QHeaderView::section {{
    background: {C['bg']};
    color: {C['muted']};
    border: none;
    border-bottom: 1px solid {C['border']};
    padding: 6px 8px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}}

/* ダイアログボタン */
QDialogButtonBox QPushButton {{
    background: transparent;
    border: 1.5px solid {C['border']};
    border-radius: 8px;
    color: {C['text']};
    font-size: 12px;
    font-weight: 600;
    padding: 8px 20px;
    min-height: 34px;
    min-width: 80px;
}}
QDialogButtonBox QPushButton:hover {{
    border-color: {C['accent']};
    color: {C['accent']};
    background: rgba(0,212,255,0.06);
}}
"""


# ── HTTP Worker ─────────────────────────────────────────
class ApiWorker(QThread):
    result = pyqtSignal(bool, str)

    def __init__(self, url, method="GET", data=None, timeout=3):
        super().__init__()
        self.url = url
        self.method = method
        self.data = data
        self.timeout = timeout

    def run(self):
        try:
            if self.method == "GET":
                r = requests.get(self.url, timeout=self.timeout)
            else:
                r = requests.post(self.url, json=self.data, timeout=self.timeout)
            ok = r.status_code == 200
            try:
                msg = r.json().get("message", r.text)
            except Exception:
                msg = r.text
            self.result.emit(ok, msg)
        except requests.exceptions.ConnectionError:
            self.result.emit(False, "接続できません")
        except requests.exceptions.Timeout:
            self.result.emit(False, "タイムアウト")
        except Exception as e:
            self.result.emit(False, str(e))


# ── ステータスドット ────────────────────────────────────
class StatusDot(QLabel):
    def __init__(self):
        super().__init__()
        self.setFixedSize(10, 10)
        self.set_unknown()

    def _style(self, color):
        self.setStyleSheet(f"background: {color}; border-radius: 5px;")

    def set_online(self):   self._style(C['green'])
    def set_offline(self):  self._style(C['red'])
    def set_checking(self): self._style(C['yellow'])
    def set_unknown(self):  self._style(C['muted'])


# ── ヘルパー ────────────────────────────────────────────
def section_label(text):
    lbl = QLabel(text.upper())
    lbl.setStyleSheet(f"""
        color: {C['muted']};
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 2px;
        padding: 0; margin: 0;
    """)
    return lbl


def separator():
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet(f"color: {C['border']}; background: {C['border']}; max-height: 1px;")
    return line


def _ghost_btn(text, color=None):
    """共通のゴーストスタイルボタン"""
    btn = QPushButton(text)
    c = color or C['border']
    tc = color or C['text']
    btn.setStyleSheet(f"""
        QPushButton {{
            background: transparent;
            border: 1.5px solid {c};
            border-radius: 8px;
            color: {tc};
            font-size: 12px;
            font-weight: 600;
            padding: 7px 14px;
            min-height: 32px;
        }}
        QPushButton:hover {{
            background: rgba(0,212,255,0.08);
            border-color: {C['accent']};
            color: {C['accent']};
        }}
    """)
    return btn


# ── カメラリストアイテム ────────────────────────────────
class CameraItem(QWidget):
    clicked = pyqtSignal(dict)

    def __init__(self, cam_info):
        super().__init__()
        self.cam = cam_info
        self.selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(10)

        self.dot = StatusDot()
        layout.addWidget(self.dot)

        name_lbl = QLabel(cam_info["name"])
        name_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {C['text']};")
        layout.addWidget(name_lbl)
        layout.addStretch()

        self.stream_badge = QLabel("● LIVE")
        self.stream_badge.setStyleSheet(f"color: {C['green']}; font-size: 10px; font-weight: 700; letter-spacing: 1px;")
        self.stream_badge.hide()
        layout.addWidget(self.stream_badge)

        self._update_style()

    def _update_style(self):
        bg = C['selected'] if self.selected else C['panel']
        border = C['accent'] if self.selected else C['border']
        bw = "2px" if self.selected else "1px"
        self.setStyleSheet(f"""
            CameraItem {{
                background: {bg};
                border: {bw} solid {border};
                border-radius: 10px;
            }}
            CameraItem:hover {{
                background: {C['hover']};
                border-color: {C['accent']};
            }}
        """)

    def set_selected(self, v):
        self.selected = v
        self._update_style()

    def set_streaming(self, v):
        self.stream_badge.setVisible(v)

    def mousePressEvent(self, e):
        self.clicked.emit(self.cam)


# ── 設定ダイアログ ──────────────────────────────────────
class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("設定")
        self.setMinimumSize(640, 520)
        self.resize(700, 580)
        self._cfg = load_config()
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(0)

        # ── NETWORK ───────────────────────────────────
        root.addWidget(section_label("Network"))
        root.addSpacing(10)

        net_grid = QGridLayout()
        net_grid.setSpacing(10)
        net_grid.setColumnStretch(1, 1)

        # Mac IP
        net_grid.addWidget(self._field_label("Mac IP"), 0, 0)
        self.mac_ip_edit = QLineEdit(self._cfg["mac_ip"])
        net_grid.addWidget(self.mac_ip_edit, 0, 1)
        auto_btn = _ghost_btn("自動検出", C['accent'])
        auto_btn.setFixedWidth(90)
        auto_btn.clicked.connect(self._detect_ip)
        net_grid.addWidget(auto_btn, 0, 2)

        # SRT ポート
        net_grid.addWidget(self._field_label("SRT ポート"), 1, 0)
        self.srt_port_edit = QLineEdit(str(self._cfg["srt_port"]))
        self.srt_port_edit.setMaximumWidth(120)
        net_grid.addWidget(self.srt_port_edit, 1, 1)

        # SRT レイテンシ
        net_grid.addWidget(self._field_label("SRT レイテンシ (ms)"), 2, 0)
        self.srt_lat_edit = QLineEdit(str(self._cfg["srt_latency"]))
        self.srt_lat_edit.setMaximumWidth(120)
        net_grid.addWidget(self.srt_lat_edit, 2, 1)

        # RTSP ポート
        net_grid.addWidget(self._field_label("RTSP ポート"), 3, 0)
        self.rtsp_port_edit = QLineEdit(str(self._cfg["rtsp_port"]))
        self.rtsp_port_edit.setMaximumWidth(120)
        net_grid.addWidget(self.rtsp_port_edit, 3, 1)

        # RTSP パス
        net_grid.addWidget(self._field_label("RTSP パス"), 4, 0)
        self.rtsp_path_edit = QLineEdit(self._cfg["rtsp_path"])
        self.rtsp_path_edit.setMaximumWidth(200)
        net_grid.addWidget(self.rtsp_path_edit, 4, 1)

        root.addLayout(net_grid)
        root.addSpacing(20)
        root.addWidget(separator())
        root.addSpacing(16)

        # ── CAMERAS ───────────────────────────────────
        root.addWidget(section_label("Cameras"))
        root.addSpacing(10)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["ID", "名前", "アイコン", "API URL"])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setAlternatingRowColors(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

        for cam in self._cfg["cameras"]:
            self._add_row(cam)

        root.addWidget(self.table, 1)
        root.addSpacing(8)

        # テーブル操作ボタン
        tbl_btns = QHBoxLayout()
        tbl_btns.setSpacing(8)
        add_btn = _ghost_btn("＋ 追加")
        add_btn.clicked.connect(self._add_camera)
        tbl_btns.addWidget(add_btn)
        del_btn = _ghost_btn("－ 削除", C['red'])
        del_btn.clicked.connect(self._remove_camera)
        tbl_btns.addWidget(del_btn)
        tbl_btns.addStretch()
        root.addLayout(tbl_btns)
        root.addSpacing(20)
        root.addWidget(separator())
        root.addSpacing(16)

        # ── ダイアログボタン ──────────────────────────
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        btns.button(QDialogButtonBox.StandardButton.Save).setText("保存")
        btns.button(QDialogButtonBox.StandardButton.Cancel).setText("キャンセル")
        btns.accepted.connect(self._save)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _field_label(self, text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"font-size: 12px; color: {C['muted']}; font-weight: 600; min-width: 160px;")
        return lbl

    def _add_row(self, cam: dict):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(cam.get("id", "")))
        self.table.setItem(row, 1, QTableWidgetItem(cam.get("name", "")))
        self.table.setItem(row, 2, QTableWidgetItem(cam.get("icon", "📷")))
        self.table.setItem(row, 3, QTableWidgetItem(cam.get("url", "")))

    def _add_camera(self):
        self._add_row({"id": "camera", "name": "新規カメラ", "icon": "📷", "url": "http://192.168.10.102:5000"})
        self.table.scrollToBottom()
        self.table.selectRow(self.table.rowCount() - 1)

    def _remove_camera(self):
        rows = sorted({i.row() for i in self.table.selectedItems()}, reverse=True)
        for r in rows:
            self.table.removeRow(r)

    def _detect_ip(self):
        """Pi URLからターゲットIPを抽出して自動検出"""
        cameras = self._cfg["cameras"]
        target = "192.168.10.102"
        if cameras:
            url = cameras[0].get("url", "")
            target = url.replace("http://", "").split(":")[0]
        ip = detect_local_ip(target)
        if ip:
            self.mac_ip_edit.setText(ip)
            self.mac_ip_edit.setStyleSheet(
                f"background: {C['panel']}; border: 1px solid {C['green']}; border-radius: 8px; color: {C['green']}; font-size: 13px; padding: 8px 12px; min-height: 36px;"
            )
        else:
            QMessageBox.warning(self, "検出失敗", f"{target} に接続できませんでした。\nIPアドレスを手動で入力してください。")

    def _save(self):
        try:
            srt_port  = int(self.srt_port_edit.text().strip())
            srt_lat   = int(self.srt_lat_edit.text().strip())
            rtsp_port = int(self.rtsp_port_edit.text().strip())
        except ValueError:
            QMessageBox.warning(self, "入力エラー", "SRT ポート・レイテンシ・RTSP ポートは整数で入力してください")
            return

        rtsp_path = self.rtsp_path_edit.text().strip() or "camera"

        cameras = []
        for r in range(self.table.rowCount()):
            cameras.append({
                "id":   (self.table.item(r, 0) or QTableWidgetItem("")).text().strip(),
                "name": (self.table.item(r, 1) or QTableWidgetItem("")).text().strip(),
                "icon": (self.table.item(r, 2) or QTableWidgetItem("📷")).text().strip(),
                "url":  (self.table.item(r, 3) or QTableWidgetItem("")).text().strip(),
            })

        cfg = {
            "mac_ip":      self.mac_ip_edit.text().strip(),
            "srt_port":    srt_port,
            "srt_latency": srt_lat,
            "rtsp_port":   rtsp_port,
            "rtsp_path":   rtsp_path,
            "cameras":     cameras,
        }
        save_config(cfg)
        self.accept()


# ── メインウィンドウ ────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pi Camera Controller")
        self.setMinimumSize(900, 800)
        self.resize(1000, 900)

        self.current_cam   = None
        self.cam_items     = {}
        self.cam_states    = {c["id"]: {"streaming": False, "url": c["url"]} for c in CAMERAS}
        self._workers      = []
        self._current_mode = "srt"

        self._zoom_timer = QTimer()
        self._zoom_timer.setSingleShot(True)
        self._zoom_timer.timeout.connect(self._apply_zoom)

        self._build_ui()
        self.setStyleSheet(STYLE)
        if CAMERAS:
            self._select_camera(CAMERAS[0])

    # ── UI構築 ──────────────────────────────────────────
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ── 左サイドバー ─────────────────────────────
        sidebar = QWidget()
        sidebar.setFixedWidth(220)
        sidebar.setStyleSheet(f"background: {C['panel']}; border-right: 1px solid {C['border']};")
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(12, 20, 12, 20)
        sb_layout.setSpacing(6)

        title = QLabel("CAMERA\nCONTROL")
        title.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {C['accent']}; letter-spacing: 3px; line-height: 1.2;")
        sb_layout.addWidget(title)
        sb_layout.addSpacing(4)

        sub = QLabel("Raspberry Pi Manager")
        sub.setStyleSheet(f"font-size: 10px; color: {C['muted']}; letter-spacing: 1px;")
        sb_layout.addWidget(sub)
        sb_layout.addSpacing(16)
        sb_layout.addWidget(separator())
        sb_layout.addSpacing(12)
        sb_layout.addWidget(section_label("Cameras"))
        sb_layout.addSpacing(8)

        # カメラリスト（動的に追加できるようにlayout参照を保持）
        self._cam_list_layout = QVBoxLayout()
        self._cam_list_layout.setSpacing(6)
        self._build_camera_list()
        sb_layout.addLayout(self._cam_list_layout)

        sb_layout.addStretch()
        sb_layout.addWidget(separator())
        sb_layout.addSpacing(8)

        # 設定ボタン
        settings_btn = QPushButton("⚙  設定")
        settings_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {C['border']};
                border-radius: 8px;
                color: {C['muted']};
                font-size: 12px;
                font-weight: 600;
                padding: 8px 12px;
                text-align: left;
            }}
            QPushButton:hover {{
                border-color: {C['accent']};
                color: {C['accent']};
                background: rgba(0,212,255,0.06);
            }}
        """)
        settings_btn.clicked.connect(self._open_settings)
        sb_layout.addWidget(settings_btn)
        sb_layout.addSpacing(6)

        ver = QLabel("v1.1.0")
        ver.setStyleSheet(f"font-size: 10px; color: {C['muted']}; text-align: center;")
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sb_layout.addWidget(ver)

        root_layout.addWidget(sidebar)

        # ── メインパネル ─────────────────────────────
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet(f"background: {C['bg']}; border: none;")

        main_panel  = QWidget()
        main_layout = QVBoxLayout(main_panel)
        main_layout.setContentsMargins(32, 28, 32, 24)
        main_layout.setSpacing(0)

        # ヘッダー
        header = QHBoxLayout()
        self.cam_title = QLabel("—")
        self.cam_title.setStyleSheet(f"font-size: 22px; font-weight: 700; color: {C['text']}; letter-spacing: 0.5px;")
        header.addWidget(self.cam_title)
        header.addStretch()

        self.status_dot = StatusDot()
        self.status_dot.setFixedSize(12, 12)
        header.addWidget(self.status_dot)

        self.status_label = QLabel("未確認")
        self.status_label.setStyleSheet(f"font-size: 12px; color: {C['muted']}; margin-left: 6px;")
        header.addWidget(self.status_label)

        main_layout.addLayout(header)
        main_layout.addSpacing(6)

        self.cam_id_label = QLabel("")
        self.cam_id_label.setStyleSheet(f"font-size: 11px; color: {C['muted']};")
        main_layout.addWidget(self.cam_id_label)
        main_layout.addSpacing(24)
        main_layout.addWidget(separator())
        main_layout.addSpacing(24)

        # ── Connection ────────────────────────────────
        main_layout.addWidget(section_label("Connection"))
        main_layout.addSpacing(12)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("http://192.168.10.102:5000")
        url_row.addWidget(self.url_input, 1)

        self.ping_btn = _ghost_btn("PING", C['accent'])
        self.ping_btn.clicked.connect(self._ping)
        url_row.addWidget(self.ping_btn)

        self.save_url_btn = _ghost_btn("保存")
        self.save_url_btn.clicked.connect(self._save_url)
        url_row.addWidget(self.save_url_btn)
        main_layout.addLayout(url_row)
        main_layout.addSpacing(12)

        # Mac IP 行
        mac_row = QHBoxLayout()
        mac_row.setSpacing(8)

        mac_label = QLabel("Mac IP")
        mac_label.setFixedWidth(52)
        mac_label.setStyleSheet(f"font-size: 12px; color: {C['muted']}; font-weight: 600;")
        mac_row.addWidget(mac_label)

        self.mac_ip_input = QLineEdit()
        self.mac_ip_input.setPlaceholderText("192.168.10.101")
        self.mac_ip_input.setText(MAC_IP)
        mac_row.addWidget(self.mac_ip_input, 1)

        self.apply_mac_ip_btn = _ghost_btn("Pi に送信", C['accent'])
        self.apply_mac_ip_btn.clicked.connect(self._apply_mac_ip)
        mac_row.addWidget(self.apply_mac_ip_btn)
        main_layout.addLayout(mac_row)
        main_layout.addSpacing(28)
        main_layout.addWidget(separator())
        main_layout.addSpacing(24)

        # ── Stream Control ────────────────────────────
        main_layout.addWidget(section_label("Stream Control"))
        main_layout.addSpacing(12)

        # モード切替
        mode_row = QHBoxLayout()
        mode_row.setSpacing(0)
        self.srt_mode_btn  = self._make_mode_btn("SRT")
        self.rtsp_mode_btn = self._make_mode_btn("RTSP")
        self.srt_mode_btn.clicked.connect(lambda: self._set_mode("srt"))
        self.rtsp_mode_btn.clicked.connect(lambda: self._set_mode("rtsp"))
        mode_row.addWidget(self.srt_mode_btn)
        mode_row.addWidget(self.rtsp_mode_btn)
        mode_row.addStretch()
        main_layout.addLayout(mode_row)
        main_layout.addSpacing(12)
        self._update_mode_btns()

        stream_row = QHBoxLayout()
        stream_row.setSpacing(12)

        self.start_btn = QPushButton("▶  START")
        self.start_btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #00C47A, stop:1 #00FF88);
                border: none; border-radius: 10px;
                color: #001A0F; font-size: 14px; font-weight: 700;
                padding: 12px 32px; min-height: 44px; letter-spacing: 1px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #00FF88, stop:1 #00C47A);
            }}
            QPushButton:disabled {{ background: {C['border']}; color: {C['muted']}; }}
        """)
        self.start_btn.clicked.connect(self._start_stream)
        stream_row.addWidget(self.start_btn)

        self.stop_btn = QPushButton("■  STOP")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #CC1F3A, stop:1 #FF3B5C);
                border: none; border-radius: 10px;
                color: #FFF; font-size: 14px; font-weight: 700;
                padding: 12px 32px; min-height: 44px; letter-spacing: 1px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #FF3B5C, stop:1 #CC1F3A);
            }}
            QPushButton:disabled {{ background: {C['border']}; color: {C['muted']}; }}
        """)
        self.stop_btn.clicked.connect(self._stop_stream)
        stream_row.addWidget(self.stop_btn)
        stream_row.addStretch()

        self.stream_status = QLabel("● OFFLINE")
        self.stream_status.setStyleSheet(f"font-size: 12px; color: {C['muted']}; font-weight: 700; letter-spacing: 1px;")
        stream_row.addWidget(self.stream_status)
        main_layout.addLayout(stream_row)
        main_layout.addSpacing(12)

        # ストリームURL表示
        self.srt_url_label = QLabel("URL: —")
        self.srt_url_label.setStyleSheet(f"""
            font-size: 11px; color: {C['muted']};
            background: {C['panel']}; border: 1px solid {C['border']};
            border-radius: 6px; padding: 6px 10px;
        """)
        self.srt_url_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.srt_url_label.setCursor(Qt.CursorShape.IBeamCursor)
        self.srt_url_label.setToolTip("クリックして選択 → Cmd+C でコピー")
        main_layout.addWidget(self.srt_url_label)
        main_layout.addSpacing(16)
        main_layout.addWidget(separator())
        main_layout.addSpacing(24)

        # ── Image Settings ────────────────────────────
        main_layout.addWidget(section_label("Image Settings"))
        main_layout.addSpacing(12)

        _apply_style = f"""
            QPushButton {{
                background: transparent; border: 1.5px solid {C['border']};
                border-radius: 8px; color: {C['text']};
                font-size: 12px; font-weight: 600;
                padding: 6px 14px; min-height: 32px;
            }}
            QPushButton:hover {{
                border-color: {C['accent2']}; color: {C['accent2']};
                background: rgba(255,107,53,0.08);
            }}
        """

        settings_grid = QGridLayout()
        settings_grid.setSpacing(16)
        settings_grid.setColumnStretch(1, 1)

        _lbl = lambda t: (lambda l: (l.setStyleSheet(f"font-size: 12px; color: {C['muted']}; font-weight: 600;"), l)[1])(QLabel(t))

        # 解像度
        settings_grid.addWidget(_lbl("解像度"), 0, 0)
        self.res_combo = QComboBox()
        for r in RESOLUTIONS:
            self.res_combo.addItem(r)
        settings_grid.addWidget(self.res_combo, 0, 1)
        self.apply_res_btn = QPushButton("適用")
        self.apply_res_btn.setStyleSheet(_apply_style)
        self.apply_res_btn.clicked.connect(self._apply_resolution)
        settings_grid.addWidget(self.apply_res_btn, 0, 2)

        # フレームレート
        settings_grid.addWidget(_lbl("フレームレート"), 1, 0)
        self.fps_combo = QComboBox()
        for fps in ["30fps", "60fps", "15fps", "10fps"]:
            self.fps_combo.addItem(fps)
        settings_grid.addWidget(self.fps_combo, 1, 1)
        self.apply_fps_btn = QPushButton("適用")
        self.apply_fps_btn.setStyleSheet(_apply_style)
        self.apply_fps_btn.clicked.connect(self._apply_fps)
        settings_grid.addWidget(self.apply_fps_btn, 1, 2)

        # ビットレート
        settings_grid.addWidget(_lbl("ビットレート"), 2, 0)
        self.bitrate_combo = QComboBox()
        for br in ["8000kbps", "4000kbps", "2000kbps", "1000kbps"]:
            self.bitrate_combo.addItem(br)
        settings_grid.addWidget(self.bitrate_combo, 2, 1)
        self.apply_bitrate_btn = QPushButton("適用")
        self.apply_bitrate_btn.setStyleSheet(_apply_style)
        self.apply_bitrate_btn.clicked.connect(self._apply_bitrate)
        settings_grid.addWidget(self.apply_bitrate_btn, 2, 2)

        main_layout.addLayout(settings_grid)
        main_layout.addSpacing(28)
        main_layout.addWidget(separator())
        main_layout.addSpacing(24)

        # ── Digital Zoom ──────────────────────────────
        main_layout.addWidget(section_label("Digital Zoom"))
        main_layout.addSpacing(12)

        zoom_row = QHBoxLayout()
        zoom_row.setSpacing(16)

        _zoom_btn_style = f"""
            QPushButton {{
                background: {C['panel']}; border: 1px solid {C['border']};
                border-radius: 8px; color: {C['text']};
                font-size: 18px; font-weight: 300;
            }}
            QPushButton:hover {{
                border-color: {C['accent']}; color: {C['accent']};
                background: rgba(0,212,255,0.08);
            }}
        """

        zoom_minus = QPushButton("−")
        zoom_minus.setFixedSize(36, 36)
        zoom_minus.setStyleSheet(_zoom_btn_style)
        zoom_minus.clicked.connect(lambda: self._adjust_zoom(-10))
        zoom_row.addWidget(zoom_minus)

        self.zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self.zoom_slider.setRange(100, 400)
        self.zoom_slider.setValue(100)
        self.zoom_slider.setTickInterval(100)
        self.zoom_slider.valueChanged.connect(self._zoom_changed)
        self.zoom_slider.sliderReleased.connect(self._apply_zoom)
        zoom_row.addWidget(self.zoom_slider, 1)

        zoom_plus = QPushButton("+")
        zoom_plus.setFixedSize(36, 36)
        zoom_plus.setStyleSheet(_zoom_btn_style)
        zoom_plus.clicked.connect(lambda: self._adjust_zoom(10))
        zoom_row.addWidget(zoom_plus)

        self.zoom_label = QLabel("1.0×")
        self.zoom_label.setFixedWidth(44)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.zoom_label.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {C['accent']};")
        zoom_row.addWidget(self.zoom_label)

        main_layout.addLayout(zoom_row)
        main_layout.addStretch()

        scroll_area.setWidget(main_panel)
        root_layout.addWidget(scroll_area, 1)

        # ステータスバー
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("カメラを選択してください")

    def _build_camera_list(self):
        """サイドバーのカメラリストを構築"""
        for cam in CAMERAS:
            item = CameraItem(cam)
            item.clicked.connect(self._select_camera)
            self.cam_items[cam["id"]] = item
            self._cam_list_layout.addWidget(item)

    # ── 設定 ────────────────────────────────────────────
    def _open_settings(self):
        dlg = SettingsDialog(self)
        dlg.setStyleSheet(STYLE)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._reload_config()

    def _reload_config(self):
        global CAMERAS, SRT_LISTEN_PORT, SRT_LATENCY, MAC_IP, RTSP_PORT, RTSP_PATH
        cfg = load_config()
        CAMERAS         = cfg["cameras"]
        SRT_LISTEN_PORT = cfg["srt_port"]
        SRT_LATENCY     = cfg["srt_latency"]
        MAC_IP          = cfg["mac_ip"]
        RTSP_PORT       = cfg["rtsp_port"]
        RTSP_PATH       = cfg["rtsp_path"]

        # サイドバー再構築
        while self._cam_list_layout.count():
            child = self._cam_list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        self.cam_items.clear()

        # 既存ストリーミング状態を引き継ぐ
        old_states = dict(self.cam_states)
        self.cam_states = {}
        for cam in CAMERAS:
            prev = old_states.get(cam["id"], {})
            self.cam_states[cam["id"]] = {
                "streaming": prev.get("streaming", False),
                "url":       cam["url"],
            }

        self._build_camera_list()

        # Mac IP 入力欄を更新
        self.mac_ip_input.setText(MAC_IP)

        # 現在選択カメラを再選択（なければ先頭へ）
        if self.current_cam and self.current_cam["id"] in self.cam_items:
            self._select_camera(next(c for c in CAMERAS if c["id"] == self.current_cam["id"]))
        elif CAMERAS:
            self._select_camera(CAMERAS[0])

        self.status_bar.showMessage("設定を更新しました")

    # ── モード切替 ──────────────────────────────────────
    def _make_mode_btn(self, text):
        btn = QPushButton(text)
        btn.setFixedSize(72, 32)
        return btn

    def _style_mode_btn(self, btn, active):
        if active:
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(0,212,255,0.15);
                    border: 1.5px solid {C['accent']};
                    border-radius: 8px;
                    color: {C['accent']};
                    font-size: 12px; font-weight: 700;
                }}
            """)
        else:
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: 1.5px solid {C['border']};
                    border-radius: 8px;
                    color: {C['muted']};
                    font-size: 12px; font-weight: 600;
                }}
                QPushButton:hover {{
                    border-color: {C['accent']};
                    color: {C['accent']};
                }}
            """)

    def _update_mode_btns(self):
        self._style_mode_btn(self.srt_mode_btn,  self._current_mode == "srt")
        self._style_mode_btn(self.rtsp_mode_btn, self._current_mode == "rtsp")

    def _set_mode(self, mode):
        if not self.current_cam or mode == self._current_mode:
            return
        url = self.url_input.text().strip()
        self._current_mode = mode
        self._update_mode_btns()
        w = ApiWorker(f"{url}/settings/mode", "POST", {"mode": mode})
        w.result.connect(lambda ok, msg: self.status_bar.showMessage(
            f"✓ モード: {mode.upper()}" if ok else f"✗ モード切替失敗 — {msg}"))
        self._workers.append(w)
        w.start()

    # ── ストリームURL表示 ────────────────────────────────
    def _start_viewer(self):
        pi_url = self.url_input.text().strip()
        pi_ip  = pi_url.replace("http://", "").split(":")[0]
        if self._current_mode == "rtsp":
            stream_url = f"rtsp://{pi_ip}:{RTSP_PORT}/{RTSP_PATH}"
            hint = "▶ RTSP配信中 — OBS / VLC 等で受信してください"
        else:
            stream_url = f"srt://{pi_ip}:{SRT_LISTEN_PORT}?mode=caller&latency={SRT_LATENCY}"
            hint = "▶ SRT配信中 — OBS 等で受信してください"
        self.srt_url_label.setText(stream_url)
        self.srt_url_label.setStyleSheet(f"""
            font-size: 11px; color: {C['accent']};
            background: {C['panel']}; border: 1px solid {C['accent']};
            border-radius: 6px; padding: 6px 10px;
        """)
        self.status_bar.showMessage(hint)

    def _stop_viewer(self):
        self.srt_url_label.setText("URL: —")
        self.srt_url_label.setStyleSheet(f"""
            font-size: 11px; color: {C['muted']};
            background: {C['panel']}; border: 1px solid {C['border']};
            border-radius: 6px; padding: 6px 10px;
        """)

    def closeEvent(self, event):
        event.accept()

    # ── カメラ選択 ──────────────────────────────────────
    def _select_camera(self, cam):
        self.current_cam = cam
        for cid, item in self.cam_items.items():
            item.set_selected(cid == cam["id"])
        self.cam_title.setText(cam["name"])
        self.cam_id_label.setText(f"ID: {cam['id']}")
        state = self.cam_states.get(cam["id"], {"streaming": False, "url": cam["url"]})
        self.url_input.setText(state["url"])
        self._update_stream_ui(state["streaming"])
        self.status_dot.set_unknown()
        self.status_label.setText("未確認")
        self.status_bar.showMessage(f"{cam['name']} を選択中")

    def _update_stream_ui(self, streaming):
        if not self.current_cam:
            return
        self.start_btn.setEnabled(not streaming)
        self.stop_btn.setEnabled(streaming)
        self.srt_mode_btn.setEnabled(not streaming)
        self.rtsp_mode_btn.setEnabled(not streaming)
        if streaming:
            self.stream_status.setText("● LIVE")
            self.stream_status.setStyleSheet(f"font-size: 12px; color: {C['green']}; font-weight: 700; letter-spacing: 1px;")
            self.cam_items[self.current_cam["id"]].set_streaming(True)
        else:
            self.stream_status.setText("● OFFLINE")
            self.stream_status.setStyleSheet(f"font-size: 12px; color: {C['muted']}; font-weight: 700; letter-spacing: 1px;")
            self.cam_items[self.current_cam["id"]].set_streaming(False)

    # ── URL保存 ─────────────────────────────────────────
    def _save_url(self):
        if not self.current_cam:
            return
        new_url = self.url_input.text().strip()
        self.cam_states[self.current_cam["id"]]["url"] = new_url
        self.status_bar.showMessage(f"URL を保存しました: {new_url}")

    # ── PING ────────────────────────────────────────────
    def _ping(self):
        if not self.current_cam:
            return
        url = self.url_input.text().strip()
        self.status_dot.set_checking()
        self.status_label.setText("確認中...")
        self.ping_btn.setEnabled(False)
        self.status_bar.showMessage(f"接続確認中: {url}/ping")
        w = ApiWorker(f"{url}/ping", timeout=3)
        w.result.connect(self._on_ping)
        self._workers.append(w)
        w.start()

    def _on_ping(self, ok, msg):
        if ok:
            self.status_dot.set_online()
            self.status_label.setText("オンライン")
            self.status_bar.showMessage(f"✓ 接続OK — {msg}")
        else:
            self.status_dot.set_offline()
            self.status_label.setText("オフライン")
            self.status_bar.showMessage(f"✗ 接続失敗 — {msg}")
        self.ping_btn.setEnabled(True)

    # ── START / STOP ─────────────────────────────────────
    def _start_stream(self):
        if not self.current_cam:
            return
        url = self.url_input.text().strip()
        self.status_bar.showMessage("ストリーム開始中...")
        res = self.res_combo.currentText()
        fps = self.fps_combo.currentText().replace("fps", "")
        w = ApiWorker(f"{url}/stream/start", "POST", {"resolution": res, "fps": int(fps)}, timeout=5)
        w.result.connect(self._on_start)
        self._workers.append(w)
        w.start()

    def _on_start(self, ok, msg):
        if ok:
            self.cam_states[self.current_cam["id"]]["streaming"] = True
            self._update_stream_ui(True)
            self.status_bar.showMessage(f"✓ ストリーム開始 — {msg}")
            QTimer.singleShot(1500, self._start_viewer)
        else:
            self.status_bar.showMessage(f"✗ 開始失敗 — {msg}")

    def _stop_stream(self):
        if not self.current_cam:
            return
        url = self.url_input.text().strip()
        self.status_bar.showMessage("ストリーム停止中...")
        w = ApiWorker(f"{url}/stream/stop", "POST", timeout=5)
        w.result.connect(self._on_stop)
        self._workers.append(w)
        w.start()

    def _on_stop(self, ok, msg):
        if ok:
            self.cam_states[self.current_cam["id"]]["streaming"] = False
            self._update_stream_ui(False)
            self._stop_viewer()
            self.status_bar.showMessage(f"✓ ストリーム停止 — {msg}")
        else:
            self.status_bar.showMessage(f"✗ 停止失敗 — {msg}")

    # ── 解像度・FPS・ビットレート適用 ──────────────────
    def _apply_resolution(self):
        if not self.current_cam:
            return
        url = self.url_input.text().strip()
        res = self.res_combo.currentText()
        w = ApiWorker(f"{url}/settings/resolution", "POST", {"resolution": res})
        w.result.connect(lambda ok, msg: self.status_bar.showMessage(
            f"✓ 解像度変更: {res}" if ok else f"✗ 失敗 — {msg}"))
        self._workers.append(w)
        w.start()

    def _apply_fps(self):
        if not self.current_cam:
            return
        url = self.url_input.text().strip()
        fps = self.fps_combo.currentText().replace("fps", "")
        w = ApiWorker(f"{url}/settings/fps", "POST", {"fps": int(fps)})
        w.result.connect(lambda ok, msg: self.status_bar.showMessage(
            f"✓ FPS変更: {fps}fps" if ok else f"✗ 失敗 — {msg}"))
        self._workers.append(w)
        w.start()

    def _apply_bitrate(self):
        if not self.current_cam:
            return
        url = self.url_input.text().strip()
        bitrate = self.bitrate_combo.currentText().replace("kbps", "")
        w = ApiWorker(f"{url}/settings/bitrate", "POST", {"bitrate": int(bitrate)})
        w.result.connect(lambda ok, msg: self.status_bar.showMessage(
            f"✓ ビットレート変更: {bitrate}kbps" if ok else f"✗ 失敗 — {msg}"))
        self._workers.append(w)
        w.start()

    def _apply_mac_ip(self):
        if not self.current_cam:
            return
        url    = self.url_input.text().strip()
        mac_ip = self.mac_ip_input.text().strip()
        if not mac_ip:
            self.status_bar.showMessage("✗ Mac IPを入力してください")
            return
        global MAC_IP
        MAC_IP = mac_ip
        w = ApiWorker(f"{url}/settings/mac_ip", "POST", {"mac_ip": mac_ip})
        w.result.connect(lambda ok, msg: self.status_bar.showMessage(
            f"✓ Mac IP送信: {mac_ip}" if ok else f"✗ 失敗 — {msg}"))
        self._workers.append(w)
        w.start()

    # ── ズーム ──────────────────────────────────────────
    def _zoom_changed(self, val):
        self.zoom_label.setText(f"{val/100:.1f}×")

    def _adjust_zoom(self, delta):
        v = max(100, min(400, self.zoom_slider.value() + delta))
        self.zoom_slider.setValue(v)
        self._zoom_timer.start(300)

    def _apply_zoom(self):
        if not self.current_cam:
            return
        url  = self.url_input.text().strip()
        zoom = self.zoom_slider.value() / 100.0
        w = ApiWorker(f"{url}/settings/zoom", "POST", {"zoom": zoom})
        w.result.connect(lambda ok, msg: self.status_bar.showMessage(
            f"✓ ズーム: {zoom:.1f}×" if ok else f"✗ 失敗 — {msg}"))
        self._workers.append(w)
        w.start()


# ── エントリポイント ────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Pi Camera Controller")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
