import serial
import time

# ⚠️ CHỈNH COM PORT NẾU CẦN
COM_PORT = "/dev/ttyUSB0"       # Thay bằng cổng RS485 thực tế nếu khác (VD: "COM4")
BAUDRATE = 9600
TIMEOUT = 0.1           # Không chặn khi đọc

# Bản đồ ánh xạ: Tủ số 1..15 → (slave_id, lock_number)
LOCKER_MAP = {
    1:  (1, 1),
    2:  (1, 2),
    3:  (1, 3),
    4:  (1, 4),
    5:  (1, 5),
    6:  (2, 1),
    7:  (2, 2),
    8:  (2, 3),
    9:  (2, 4),
    10: (3, 1),
    11: (3, 2),
    12: (3, 3),
    13: (3, 4),
    14: (3, 5),
    15: (3, 6),
}

ser = None  # Biến toàn cục lưu đối tượng serial

def init_serial():
    """Khởi tạo cổng serial nếu chưa có."""
    global ser
    if ser is None or not ser.is_open:
        ser = serial.Serial(COM_PORT, BAUDRATE, timeout=TIMEOUT)
        ser.setDTR(False)  # Chuyển về chế độ nhận
    return ser

def send_unlock(slave_id, lock_num):
    """Gửi gói mở tủ dạng [0xA5, slave_id, lock_num]."""
    pkt = bytes([0xA5, slave_id, lock_num])
    try:
        ser.setDTR(True)          # DE=1 → TX
        time.sleep(0.002)
        ser.write(pkt)
        ser.flush()
        print(f"[>>] Sent unlock: {list(pkt)}")
        time.sleep(0.002)
        ser.setDTR(False)         # DE=0 → RX
    except Exception as e:
        raise RuntimeError(f"Lỗi khi gửi lệnh mở tủ: {e}")

def open_locker(locker_number: int):
    """
    Mở tủ thật sự. Truyền vào số tủ từ 1 đến 15.
    """
    if locker_number not in LOCKER_MAP:
        raise ValueError("Số tủ không hợp lệ. Vui lòng chọn từ 1 đến 15.")
    slave_id, lock_num = LOCKER_MAP[locker_number]
    init_serial()
    send_unlock(slave_id, lock_num)
    print(f"[✓] Đã mở tủ số {locker_number} (Slave {slave_id}, Lock {lock_num})")