import sys
import cv2
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QImage, QPixmap, QAction
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QPushButton,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QMenu,
    QComboBox,
    QSizePolicy,
)


def probe_camera_indices(max_index: int = 10):
    found = []
    for i in range(max_index + 1):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cap is not None and cap.isOpened():
            found.append(i)
            cap.release()
        else:
            try:
                if cap is not None:
                    cap.release()
            except Exception:
                pass
    return found


class MirrorCamWidget(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Spion - Webcam Preview")
        self.resize(700, 520)

        self.cap = None
        self.camera_on = False
        self.selected_index = None
        self._last_image = None

        self.mini_mode = False
        self.always_on_top = False
        
        self.mini_square = 200  # kamu bisa ganti 160/180/220 sesuai selera
        self._enforcing_square = False

        self._dragging = False
        self._drag_offset = QPoint(0, 0)

        # Video label
        self.video_label = QLabel()
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setText("Camera OFF\nPilih kamera dulu, lalu Turn ON.")
        self.video_label.setStyleSheet(
            "QLabel { background: #111; color: #ddd; border: 1px solid #333; }"
        )
        self.video_label.setScaledContents(False)
        self.video_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.video_label.setMinimumSize(1, 1)

        # Camera selection row (we will hide it in mini mode)
        self.combo_cams = QComboBox()
        self.combo_cams.setMinimumWidth(160)
        self.combo_cams.currentIndexChanged.connect(self._on_camera_changed)

        self.btn_refresh = QPushButton("Refresh cameras")
        self.btn_refresh.clicked.connect(self.refresh_cameras)

        self.top_row_widget = QWidget()
        top_row = QHBoxLayout(self.top_row_widget)
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)
        top_row.addWidget(QLabel("Camera:"))
        top_row.addWidget(self.combo_cams)
        top_row.addWidget(self.btn_refresh)
        top_row.addStretch(1)

        # Controls row (we will make it compact in mini mode)
        self.btn_toggle_cam = QPushButton("Turn ON")
        self.btn_toggle_cam.clicked.connect(self.toggle_camera)

        self.btn_toggle_mode = QPushButton("Mini Mode")
        self.btn_toggle_mode.clicked.connect(self.toggle_mini_mode)

        self.btn_always_on_top = QPushButton("Always on top: OFF")
        self.btn_always_on_top.clicked.connect(self.toggle_always_on_top)

        self.btn_exit = QPushButton("Exit")
        self.btn_exit.clicked.connect(self.close)

        self.controls_widget = QWidget()
        controls = QHBoxLayout(self.controls_widget)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(8)
        controls.addWidget(self.btn_toggle_cam)
        controls.addWidget(self.btn_toggle_mode)
        controls.addWidget(self.btn_always_on_top)
        controls.addWidget(self.btn_exit)

        # Root layout
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)
        root.addWidget(self.top_row_widget)
        root.addWidget(self.video_label, 1)
        root.addWidget(self.controls_widget)

        # Timer
        self.timer = QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.update_frame)

        self._apply_window_flags()
        self._apply_mini_ui()  # sets sizes/styles according to mode
        self.refresh_cameras()

    # ---------- camera list ----------
    def refresh_cameras(self):
        if self.camera_on:
            self.stop_camera()

        indices = probe_camera_indices(max_index=10)

        self.combo_cams.blockSignals(True)
        self.combo_cams.clear()

        if indices:
            for idx in indices:
                self.combo_cams.addItem(f"Camera {idx}", idx)
            self.combo_cams.setCurrentIndex(0)
            self.selected_index = self.combo_cams.currentData()
            self.btn_toggle_cam.setEnabled(True)
            self._set_status_text("Camera OFF\nKlik Turn ON untuk mulai preview.")
        else:
            self.selected_index = None
            self.combo_cams.addItem("No camera found", None)
            self.btn_toggle_cam.setEnabled(False)
            self._set_status_text("Tidak ada kamera terdeteksi.\nCoba colok kamera lalu klik Refresh.")

        self.combo_cams.blockSignals(False)

    def _on_camera_changed(self):
        idx = self.combo_cams.currentData()
        if self.camera_on:
            self.stop_camera()
        self.selected_index = idx

        if idx is None:
            self.btn_toggle_cam.setEnabled(False)
            self._set_status_text("Pilih kamera yang valid dulu.")
        else:
            self.btn_toggle_cam.setEnabled(True)
            self._set_status_text("Camera OFF\nKlik Turn ON untuk mulai preview.")

    # ---------- camera handling ----------
    def start_camera(self):
        if self.camera_on:
            return
        if self.selected_index is None:
            self._set_status_text("Pilih kamera dulu sebelum Turn ON.")
            return

        self.cap = cv2.VideoCapture(int(self.selected_index), cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            self.cap = None
            self._set_status_text(f"Failed to open camera index {self.selected_index}.")
            return

        self.camera_on = True
        self.btn_toggle_cam.setText("Turn OFF")
        self.combo_cams.setEnabled(False)
        self.btn_refresh.setEnabled(False)
        self.timer.start()

    def stop_camera(self):
        if not self.camera_on:
            return

        self.timer.stop()
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
        self.cap = None
        self.camera_on = False
        self._last_image = None

        self.btn_toggle_cam.setText("Turn ON")
        self.combo_cams.setEnabled(True)
        self.btn_refresh.setEnabled(True)

        self.video_label.setPixmap(QPixmap())
        self._set_status_text("Camera OFF\nKlik Turn ON untuk mulai preview.")

    def toggle_camera(self):
        if self.camera_on:
            self.stop_camera()
        else:
            self.start_camera()

    def update_frame(self):
        if not self.camera_on or self.cap is None:
            return

        ok, frame = self.cap.read()
        if not ok or frame is None:
            self._set_status_text("Camera read failed.")
            return
        
        # Mirror (Flip horizontal)
        frame = cv2.flip(frame,1)

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        img = QImage(rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
        self._last_image = img.copy()
        self._render_last_image()

    def _render_last_image(self):
        if self._last_image is None:
            return
        target = self.video_label.size()
        if target.width() <= 1 or target.height() <= 1:
            return

        pix = QPixmap.fromImage(self._last_image).scaled(
            target, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation,
        )
        
        # Crop center to exactly match the label size
        x = max(0, (pix.width() - target.width()) // 2)
        y = max(0, (pix.height() - target.height()) // 2)
        pix = pix.copy(x, y, target.width(), target.height())
        
        self.video_label.setPixmap(pix)

    def _set_status_text(self, text: str):
        self.video_label.setPixmap(QPixmap())
        self.video_label.setText(text)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Paksa mini mode tetap kotak supaya nggak jadi "panjang"
        if self.mini_mode and not self._enforcing_square:
            self._enforcing_square = True
            try:
                s = min(self.width(), self.height())
                if self.width() != s or self.height() != s:
                    self.resize(s, s)
            finally:
                self._enforcing_square = False
        self._render_last_image()

    # ---------- mini ui / flags ----------
    def toggle_mini_mode(self):
        self.mini_mode = not self.mini_mode

        if self.mini_mode:
            # Smaller default mini size (tweak if you want)
            s = self.mini_square
            self.resize(s, s)
            self.btn_toggle_mode.setText("Normal Mode")
        else:
            self.resize(700, 520)
            self.btn_toggle_mode.setText("Mini Mode")

        self._apply_window_flags()
        self._apply_mini_ui()
        self.show()

    def _apply_mini_ui(self):
        if self.mini_mode:
            # Hide camera selector row to save space
            self.top_row_widget.setVisible(False)
            self.controls_widget.setVisible(False)

            # Compact buttons
            for b in (self.btn_toggle_cam, self.btn_toggle_mode, self.btn_always_on_top, self.btn_exit):
                b.setFixedHeight(22)
                b.setStyleSheet("QPushButton { font-size: 11px; padding: 2px 6px; }")

            # Tighter margins
            layout = self.layout()
            layout.setContentsMargins(4, 4, 4, 4)
            layout.setSpacing(4)

            # Make controls row smaller visually
            self.controls_widget.setStyleSheet("")

        else:
            self.top_row_widget.setVisible(True)
            self.controls_widget.setVisible(True)

            for b in (self.btn_toggle_cam, self.btn_toggle_mode, self.btn_always_on_top, self.btn_exit):
                b.setFixedHeight(0)  # reset
                b.setStyleSheet("")

            layout = self.layout()
            layout.setContentsMargins(10, 10, 10, 10)
            layout.setSpacing(8)

    def toggle_always_on_top(self):
        self.always_on_top = not self.always_on_top
        self.btn_always_on_top.setText(
            f"Always on top: {'ON' if self.always_on_top else 'OFF'}"
        )
        self._apply_window_flags()
        self.show()

    def _apply_window_flags(self):
        flags = Qt.Window
        if self.mini_mode:
            flags |= Qt.FramelessWindowHint
        if self.always_on_top:
            flags |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)

        if self.mini_mode:
            self.setStyleSheet("QWidget { background: #0b0b0b; }")
        else:
            self.setStyleSheet("")

    # ---------- drag support ----------
    def mousePressEvent(self, event):
        if self.mini_mode and event.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.mini_mode and self._dragging:
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            self.move(new_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.mini_mode and event.button() == Qt.LeftButton:
            self._dragging = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ---------- context menu ----------
    def contextMenuEvent(self, event):
        menu = QMenu(self)

        act_cam = QAction("Turn OFF camera" if self.camera_on else "Turn ON camera", self)
        act_cam.triggered.connect(self.toggle_camera)
        menu.addAction(act_cam)

        act_mode = QAction("Normal Mode" if self.mini_mode else "Mini Mode", self)
        act_mode.triggered.connect(self.toggle_mini_mode)
        menu.addAction(act_mode)

        act_top = QAction(
            "Always on top: ON" if self.always_on_top else "Always on top: OFF",
            self,
        )
        act_top.triggered.connect(self.toggle_always_on_top)
        menu.addAction(act_top)

        menu.addSeparator()

        act_refresh = QAction("Refresh cameras", self)
        act_refresh.setEnabled(not self.camera_on)
        act_refresh.triggered.connect(self.refresh_cameras)
        menu.addAction(act_refresh)

        act_exit = QAction("Exit", self)
        act_exit.triggered.connect(self.close)
        menu.addAction(act_exit)

        menu.exec(event.globalPos())

    def closeEvent(self, event):
        self.stop_camera()
        event.accept()


def main():
    app = QApplication(sys.argv)
    w = MirrorCamWidget()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()