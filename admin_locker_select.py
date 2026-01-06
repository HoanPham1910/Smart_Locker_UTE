from PyQt6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QPushButton, QGridLayout, QMessageBox, QHBoxLayout
)
from PyQt6.QtCore import Qt
import sqlite3
from datetime import datetime

DB_PATH = "locker_system.db"

def get_all_lockers():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT locker_id, status FROM lockers ORDER BY locker_id")
    data = cursor.fetchall()
    conn.close()
    return data

def assign_locker_to_user(email, locker_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("UPDATE users SET locker_id = ? WHERE email = ?", (locker_id, email))
    cursor.execute("UPDATE lockers SET status = 'in_use', assigned_to = ?, last_update = ? WHERE locker_id = ?",
                   (email, now, locker_id))
    conn.commit()
    conn.close()

class AdminLockerSelect(QWidget):
    def __init__(self, stacked_widget):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.setup_ui()
        self.showFullScreen()  # ✅ Hiển thị fullscreen

    def setup_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer_layout.addStretch(1)
        
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.setSpacing(40)
        layout.addStretch(1)

        title = QLabel("Chọn ngăn tủ cho người dùng")
        title.setStyleSheet("font-size: 48px; font-weight: bold; color: black;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("🟥: đang sử dụng     🟩: còn trống")
        subtitle.setStyleSheet("font-size: 32px; font-weight: bold; color: gray;")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.grid = QGridLayout()
        self.grid.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.grid.setHorizontalSpacing(25)
        self.grid.setVerticalSpacing(20)
        self.grid.setContentsMargins(10, 10, 10, 10)
        self.grid.setSizeConstraint(QGridLayout.SizeConstraint.SetMinimumSize)

        grid_wrapper = QHBoxLayout()
        grid_wrapper.addStretch()
        grid_wrapper.addLayout(self.grid)
        grid_wrapper.addStretch()

        self.back_btn = QPushButton("⬅ Quay lại")
        self.back_btn.setFixedSize(250, 100)
        self.back_btn.setStyleSheet("""
            QPushButton {
                font-size: 36px;
                font-weight: bold;
                border-radius: 20px;
                background-color: #6c757d;
                color: white;
            }
            QPushButton:hover {
                background-color: #343a40;
            }
            QPushButton:pressed {
                background-color: #23272b;
            }
        """)
        self.back_btn.clicked.connect(self.goto_back)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addLayout(grid_wrapper)
        layout.addWidget(self.back_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch(1)
        outer_layout.addLayout(layout)
        outer_layout.addStretch(1)
        self.refresh_locker_status()

    def refresh_locker_status(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        lockers = get_all_lockers()
        for i, (locker_id, status) in enumerate(lockers):
            color = "green" if status == "available" else "red"
            btn = QPushButton(f"Tủ {locker_id}")
            btn.setFixedSize(200, 100)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {color};
                    color: white;
                    font-weight: bold;
                    font-size: 32px;
                    border-radius: 25px;
                    text-align: center;
                }}
            """)
            btn.setEnabled(status == "available")
            btn.clicked.connect(lambda _, lid=locker_id: self.select_locker(lid))
            self.grid.addWidget(btn, i // 5, i % 5)

    def select_locker(self, locker_id):
        email = getattr(self.stacked_widget, "new_user_info", {}).get("email", None)
        if not email:
            QMessageBox.critical(self, "Lỗi", "Không tìm thấy email người dùng.")
            return

        assign_locker_to_user(email, locker_id)
        QMessageBox.information(self, "Thành công", f"✅ Đã gán tủ {locker_id} cho người dùng.")
        self.refresh_locker_status()

    def goto_back(self):
        self.stacked_widget.setCurrentIndex(6)
