from PyQt6 import QtWidgets
from PyQt6.QtWidgets import QWidget, QMessageBox, QVBoxLayout, QHBoxLayout, QComboBox, QLabel
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from borrow import Ui_user_borrow
import requests
from custom_line_edit import CustomLineEdit
import json
from datetime import datetime
from functools import wraps
from locker_opener import open_locker

class APIWorker(QThread):
    """Worker thread for API calls to avoid blocking UI"""
    
    finished = pyqtSignal()
    error = pyqtSignal(str)
    success = pyqtSignal(dict)
    
    def __init__(self, method, url, data=None, params=None):
        super().__init__()
        self.method = method
        self.url = url
        self.data = data
        self.params = params
    
    def run(self):
        try:
            if self.method == 'GET':
                response = requests.get(self.url, params=self.params, timeout=5)
            elif self.method == 'POST':
                response = requests.post(self.url, json=self.data, timeout=5)
            else:
                raise ValueError(f"Unsupported method: {self.method}")
            
            response.raise_for_status()
            self.success.emit(response.json())
            
        except requests.exceptions.ConnectionError:
            self.error.emit("Không thể kết nối đến server. Kiểm tra kết nối mạng.")
        except requests.exceptions.Timeout:
            self.error.emit("Hết thời gian kết nối. Server không phản hồi.")
        except requests.exceptions.HTTPError as e:
            self.error.emit(f"Lỗi HTTP: {e.response.status_code}")
        except Exception as e:
            self.error.emit(f"Lỗi: {str(e)}")
        finally:
            self.finished.emit()


class OTPValidator:
    """Validates OTP from database"""
    
    def __init__(self, api_url="http://localhost:8080"):
        self.api_url = api_url
        self.cached_students = {}
        self.last_fetch = None
    
    def fetch_students_from_api(self):
        """Fetch students list from Flask API"""
        try:
            response = requests.get(f"{self.api_url}/api/students", timeout=5)
            response.raise_for_status()
            data = response.json()
            
            if data.get('success'):
                self.cached_students = {
                    student['mssv']: student 
                    for student in data.get('students', [])
                }
                self.last_fetch = datetime.now()
                return True
            return False
        except Exception as e:
            print(f"Error fetching students: {e}")
            return False
    
    def verify_otp(self, mssv, entered_otp):
        """Verify OTP for given MSSV"""
        if mssv not in self.cached_students:
            return False, "MSSV không tìm thấy"
        
        student = self.cached_students[mssv]
        stored_otp = student.get('otp', '')
        
        if str(entered_otp) == str(stored_otp):
            return True, "Password chính xác"
        else:
            return False, "Password không đúng"
    
    def get_student_info(self, mssv):
        """Get student information"""
        return self.cached_students.get(mssv, None)
    
    def get_all_students(self):
        """Get all cached students"""
        return list(self.cached_students.keys())

class UserBorrowWindow(QtWidgets.QWidget):
   
    input_focused = pyqtSignal(object)
    
    def __init__(self, stacked_widget=None, api_url="http://localhost:8080"):
        super().__init__()
        self.stacked_widget = stacked_widget
        self.api_url = api_url

        self.ui = Ui_user_borrow()
        self.ui.setupUi(self)

        # State
        self.otp_validator = OTPValidator(api_url)
        self.current_worker = None
        self.authenticated_mssv = None

        # Setup
        self._setup_ui()
        self._setup_connections()
        self._load_students_list()

       
    # --------------------------------------------------------------------
    # SETUP UI
    # --------------------------------------------------------------------
    def _setup_ui(self):

        # ==============================
        # Replace password QLineEdit
        # ==============================
        old_widget = self.ui.line_pass_borrow
        parent = old_widget.parent()

        if parent is None:
            print("Warning: line_pass_borrow has no parent. Skipping replacement.")
            self.ui.line_pass_borrow = CustomLineEdit()
        else:
            parent_layout = parent.layout()
            
            if parent_layout is None:
                print("Warning: parent widget has no layout. Creating new CustomLineEdit without replacement.")
                self.ui.line_pass_borrow = CustomLineEdit()
            else:
                # Safe to replace
                self.ui.line_pass_borrow = CustomLineEdit()
                new = self.ui.line_pass_borrow
                new.setObjectName(old_widget.objectName())
                parent_layout.replaceWidget(old_widget, new)
                old_widget.deleteLater()

        # Setup CustomLineEdit
        new = self.ui.line_pass_borrow
        new.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
        new.setPlaceholderText("Nhập Password")
        new.setMinimumHeight(45)
        new.setMinimumWidth(260)
        new.setStyleSheet("""
            QLineEdit {
                background: white;
                color: black;
                border: 2px solid black;
                border-radius: 10px;
                padding: 6px 10px;
                selection-background-color: #bcdcff;
                selection-color: black;
            }

            QLineEdit:focus {
                border: 2px solid #1e90ff;
            }

            QLineEdit::placeholder {
                color: #8a8a8a;
            }
        """)

        # ✅ CONNECT CustomLineEdit focused signal to emit input_focused
        if hasattr(new, 'focused'):
            new.focused.connect(self._on_line_edit_focused)
        
        # Also connect directly to keyboard if stacked_widget exists
        if self.stacked_widget and hasattr(self.stacked_widget, 'keyboard'):
            if hasattr(new, 'focused'):
                new.focused.connect(
                    lambda widget: (
                        self.stacked_widget.keyboard.set_target_input(widget),
                        self.stacked_widget.keyboard.show()
                    )
                )

        # ==============================
        # GROUP BORROW
        # ==============================
        self.ui.grp_borrow.setMinimumWidth(600)
        self.ui.grp_borrow.setMinimumHeight(370)
        self.ui.grp_borrow.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred,
            QtWidgets.QSizePolicy.Policy.Fixed
        )
        self.ui.grp_borrow.hide()

        # Buttons size
        self.ui.bt_outlet.setFixedWidth(260)
        self.ui.bt_back_2.setFixedWidth(120)
        self.ui.bt_back_2.setFixedHeight(55)

        # Create layout inside group box
        borrow_layout = QVBoxLayout()
        borrow_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        borrow_layout.addWidget(self.ui.label_2, alignment=Qt.AlignmentFlag.AlignCenter)
        borrow_layout.addSpacing(20)
        borrow_layout.addWidget(self.ui.bt_outlet, alignment=Qt.AlignmentFlag.AlignCenter)
        borrow_layout.addSpacing(20)

        back_row = QHBoxLayout()
        back_row.addStretch()
        back_row.addWidget(self.ui.bt_back_2)
        borrow_layout.addLayout(back_row)

        self.ui.grp_borrow.setLayout(borrow_layout)

        # ==============================
        # MAIN LAYOUT
        # ==============================
        main_layout = QVBoxLayout(self)
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        container_layout.setSpacing(20)

        self.ui.bt_back_1.setFixedWidth(180)
        self.ui.bt_back_1.setFixedHeight(90)
        # Title
        if hasattr(self.ui, "lb_title"):
            container_layout.addWidget(self.ui.lb_title, alignment=Qt.AlignmentFlag.AlignCenter)
            container_layout.addSpacing(20)

        # MSSV row
        mssv_h = QHBoxLayout()
        mssv_h.addStretch()
        mssv_h.addWidget(self.ui.mssv_label)
        mssv_h.addSpacing(30)
        mssv_h.addWidget(self.ui.combo_mssv)
        mssv_h.addStretch()

        # PASS row
        pass_h = QHBoxLayout()
        pass_h.addStretch()
        pass_h.addWidget(self.ui.label)
        pass_h.addSpacing(30)
        pass_h.addWidget(self.ui.line_pass_borrow)
        pass_h.addStretch()

        # BUTTON Row
        btn_h = QHBoxLayout()
        btn_h.addStretch()
        btn_h.addWidget(self.ui.bt_xacnhan)
        btn_h.addSpacing(30)
        btn_h.addWidget(self.ui.bt_reload)
        btn_h.addStretch()

        # ----- BACK BUTTON (bottom-right) -----
        back_ui = QHBoxLayout()
        back_ui.addStretch()
        back_ui.addWidget(self.ui.bt_back_1)


        container_layout.addLayout(mssv_h)
        container_layout.addSpacing(40)
        container_layout.addLayout(pass_h)
        container_layout.addSpacing(40)
        container_layout.addLayout(btn_h)
        container_layout.addSpacing(40)
        container_layout.addStretch()
        container_layout.addLayout(back_ui)
        container_layout.addSpacing(10)
        container_layout.addWidget(self.ui.grp_borrow, alignment=Qt.AlignmentFlag.AlignCenter)

        main_layout.addWidget(container)

        # Combo style
        self.ui.combo_mssv.setMinimumWidth(220)
        self.ui.combo_mssv.setMinimumHeight(35)

    # ✅ ADD THIS METHOD
    def _on_line_edit_focused(self, widget):
        """Emit input_focused signal when CustomLineEdit is focused"""
        self.input_focused.emit(widget)

    # --------------------------------------------------------------------
    # CONNECTIONS
    # --------------------------------------------------------------------
    def _setup_connections(self):
        self.ui.bt_xacnhan.clicked.connect(self.check_password)
        self.ui.bt_outlet.clicked.connect(self.open_outlet_page)
        self.ui.line_pass_borrow.returnPressed.connect(self.check_password)
        self.ui.bt_reload.clicked.connect(self.reload_students)
        self.ui.bt_back_2.clicked.connect(self.back_otp)
        self.ui.bt_back_1.clicked.connect(self.goto_back)
    # --------------------------------------------------------------------
    # LOAD STUDENTS
    # --------------------------------------------------------------------
    def _load_students_list(self):
        self.ui.bt_xacnhan.setEnabled(False)
        self.ui.bt_xacnhan.setText("Đang tải danh sách...")

        self.current_worker = APIWorker("GET", f"{self.api_url}/api/students")
        self.current_worker.success.connect(self._on_students_loaded)
        self.current_worker.error.connect(self._on_load_error)
        self.current_worker.start()

    def _on_students_loaded(self, response):
        if response.get("success"):
            students = response.get("students", [])
            mssv_list = [s["mssv"] for s in students]

            self.ui.combo_mssv.clear()
            self.ui.combo_mssv.addItems(mssv_list)

            self.otp_validator.cached_students = {s["mssv"]: s for s in students}

            self.ui.bt_xacnhan.setText("Xác nhận")
            self.ui.bt_xacnhan.setEnabled(True)
        else:
            self._on_load_error("Không thể tải danh sách sinh viên")

    def reload_students(self):
        self.ui.bt_xacnhan.setEnabled(False)
        self.ui.bt_xacnhan.setText("Đang tải lại...")

        self.ui.combo_mssv.clear()

        self.current_worker = APIWorker("GET", f"{self.api_url}/api/students")
        self.current_worker.success.connect(self._on_students_loaded)
        self.current_worker.error.connect(self._on_load_error)
        self.current_worker.start()

    def _on_load_error(self, msg):
        QMessageBox.critical(self, "Lỗi", msg)
        self.ui.bt_xacnhan.setText("Xác nhận")
        self.ui.bt_xacnhan.setEnabled(True)

    # --------------------------------------------------------------------
    # PASSWORD CHECK
    # --------------------------------------------------------------------
    def check_password(self):
        mssv = self.ui.combo_mssv.currentText().strip()
        otp = self.ui.line_pass_borrow.text().strip()

        if not mssv:
            QMessageBox.warning(self, "Lỗi", "Vui lòng chọn MSSV!")
            return

        if not otp:
            QMessageBox.warning(self, "Lỗi", "Vui lòng nhập Password!")
            return

        ok, msg = self.otp_validator.verify_otp(mssv, otp)

        if ok:
            self._on_otp_success(mssv)
        else:
            self._on_otp_failure(msg)

    def _on_otp_success(self, mssv):
        self.authenticated_mssv = mssv

        self.ui.grp_borrow.show()
        self.ui.bt_xacnhan.hide()
        self.ui.bt_reload.hide()
        self.ui.bt_back_1.hide()
        self.ui.label.hide()
        self.ui.line_pass_borrow.hide()
        self.ui.combo_mssv.hide()
        self.ui.mssv_label.hide()

        student = self.otp_validator.get_student_info(mssv)
        ho_ten = student.get("ho_ten", "Sinh viên") if student else "Sinh viên"

        QMessageBox.information(self, "Thành công", f"Password chính xác!\nXin chào {ho_ten}")

    def _on_otp_failure(self, msg):
        self.ui.grp_borrow.hide()
        self.ui.line_pass_borrow.clear()
        QMessageBox.critical(self, "Sai Password", msg)

    def back_otp(self):
        self.ui.grp_borrow.hide()
        self.ui.mssv_label.show()
        self.ui.combo_mssv.show()
        self.ui.bt_xacnhan.show()
        self.ui.bt_reload.show()
        self.ui.bt_back_1.show()
        self.ui.label.show()
        self.ui.line_pass_borrow.show()

    def open_outlet_page(self):
        if self.authenticated_mssv:
            print(f">>> User {self.authenticated_mssv} chọn Outlet")
            open_locker(2)
        else:
            QMessageBox.warning(self, "Lỗi", "Chưa xác thực!")

    def clear_all_fields(self):
        """Clear all fields when page changes"""
        self.ui.combo_mssv.setCurrentIndex(0)
        self.ui.line_pass_borrow.clear()
        self.authenticated_mssv = None
        self.ui.grp_borrow.hide()
        self.ui.bt_xacnhan.show()
        self.ui.bt_reload.show()
        self.ui.label.show()
        self.ui.line_pass_borrow.show()
        self.ui.combo_mssv.show()
        self.ui.mssv_label.show()
    def goto_back(self):
        self.stacked_widget.setCurrentIndex(0)

# Test run
if __name__ == "__main__":
    import sys
    app = QtWidgets.QApplication(sys.argv)
    window = UserBorrowWindow(api_url="http://localhost:8080")
    window.show()
    sys.exit(app.exec())