from PyQt6.QtWidgets import QWidget, QLabel, QVBoxLayout, QPushButton, QMessageBox, QHBoxLayout, QProgressDialog, QSizePolicy
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from otp_manager import generate_otp
from otp_sender import send_otp_email
from user_manager import get_email_by_mssv

class OTPSenderThread(QThread):
    success = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, email, otp):
        super().__init__()
        self.email = email
        self.otp = otp

    def run(self):
        try:
            send_otp_email(self.email, self.otp)
            self.success.emit()
        except Exception as e:
            self.failed.emit(str(e))

class UserAuthMethodSelect(QWidget):
    def __init__(self, stacked_widget):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.setup_ui()

    def setup_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(100, 100, 100, 100)
        outer_layout.setSpacing(60)
        outer_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Tiêu đề
        self.title_label = QLabel("CHỌN PHƯƠNG THỨC ĐĂNG NHẬP")
        self.title_label.setStyleSheet("font-size: 36px; font-weight: bold; color: #001F8B;")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer_layout.addWidget(self.title_label)

        # ✅ Style nút chính: giảm font-size xuống 32px
        button_style = """
            QPushButton {
                font-size: 28px;
                font-weight: bold;
                border-radius: 20px;
                padding: 20px 40px;
                background-color: #007BFF;
                color: white;
            }
            QPushButton:hover {
                background-color: #0056b3;
            }
            QPushButton:pressed {
                background-color: #004494;
            }
        """

        back_button_style = """
            QPushButton {
                font-size: 28px;
                font-weight: bold;
                border-radius: 20px;
                padding: 20px 40px;
                background-color: #6c757d;
                color: white;
            }
            QPushButton:hover {
                background-color: #5a6268;
            }
        """

        button_row = QHBoxLayout()
        button_row.setSpacing(80)
        button_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.otp_btn = QPushButton("OTP")
        self.otp_btn.setFixedSize(400, 150)
        self.otp_btn.setStyleSheet(button_style)
        self.otp_btn.clicked.connect(self.send_otp_and_goto_otp)
        button_row.addWidget(self.otp_btn)

        self.rfid_btn = QPushButton("Thẻ RFID")
        self.rfid_btn.setFixedSize(400, 150)
        self.rfid_btn.setStyleSheet(button_style)
        self.rfid_btn.clicked.connect(self.goto_rfid)
        button_row.addWidget(self.rfid_btn)
        self.fingerprint_btn = QPushButton("Vân Tay")
        self.fingerprint_btn.setFixedSize(400, 150)
        self.fingerprint_btn.setStyleSheet(button_style)
        self.fingerprint_btn.clicked.connect(self.goto_fingerprint)
        button_row.addWidget(self.fingerprint_btn)

        outer_layout.addLayout(button_row)

        self.back_btn = QPushButton("⬅ Quay lại")
        self.back_btn.setFixedSize(400, 150)
        self.back_btn.setStyleSheet(back_button_style)
        self.back_btn.clicked.connect(self.go_back)
        outer_layout.addWidget(self.back_btn, alignment=Qt.AlignmentFlag.AlignCenter)

        self.setLayout(outer_layout)

    def send_otp_and_goto_otp(self):
        mssv = getattr(self.stacked_widget, "current_mssv", None)
        if not mssv:
            QMessageBox.warning(self, "Lỗi", "Không tìm thấy MSSV người dùng.")
            return

        email = get_email_by_mssv(mssv)
        if not email:
            QMessageBox.warning(self, "Lỗi", "Không tìm thấy email tương ứng với MSSV.")
            return

        self.stacked_widget.user_email = email

        self.progress_dialog = QProgressDialog("⏳ Đang gửi mã OTP đến email của bạn...", None, 0, 0, self)
        self.progress_dialog.setWindowTitle("Đang xử lý")
        self.progress_dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.progress_dialog.setCancelButton(None)
        self.progress_dialog.setMinimumDuration(0)
        self.progress_dialog.show()

        try:
            otp = generate_otp(email)
            self.thread = OTPSenderThread(email, otp)
            self.thread.success.connect(self.otp_sent_success)
            self.thread.failed.connect(self.otp_sent_failed)
            self.thread.start()
        except Exception as e:
            self.progress_dialog.cancel()
            QMessageBox.critical(self, "Lỗi", f"Gửi OTP thất bại: {str(e)}")

    def otp_sent_success(self):
        self.progress_dialog.cancel()
        QMessageBox.information(self, "Thành công", "✅ OTP đã được gửi qua email!")
        self.stacked_widget.setCurrentIndex(3)

    def otp_sent_failed(self, error_message):
        self.progress_dialog.cancel()
        QMessageBox.critical(self, "Lỗi gửi OTP", error_message)

    def goto_rfid(self):
        self.stacked_widget.setCurrentIndex(4)

    def goto_fingerprint(self):
        self.stacked_widget.setCurrentIndex(13)

    def go_back(self):
        self.stacked_widget.setCurrentIndex(14)
