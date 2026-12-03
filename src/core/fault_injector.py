"""
Module: fault_injector.py
Mô tả: Module chèn lỗi (Fault Injection) phục vụ kiểm thử tính bền vững và khả năng chịu lỗi.
Hỗ trợ: Bơm sai lệch Checksum, chèn độ trễ (Delay/Timeout), và giả lập crash tiến trình.
"""

from __future__ import annotations

import os
import random
import sys
import time


class FaultInjector:
    """
    Bộ chèn lỗi kiểm thử (Fault Injection Engine) cho hệ thống IPC.

    Cung cấp các cơ chế mô phỏng sự cố mạng, hỏng dữ liệu và sự cố tiến trình:
    - Checksum corruption: Giả lập lỗi toàn vẹn dữ liệu đường truyền.
    - Delay injection: Giả lập tắc nghẽn hoặc trễ bất thường để kích hoạt timeout.
    - Process crash simulation: Giả lập tiến trình bị kill cưỡng bức (os._exit).
    """

    def __init__(
        self,
        checksum_fail_rate: float = 0.0,
        delay_range: tuple[float, float] = (0.0, 0.0),
        crash_rate: float = 0.0,
    ) -> None:
        """
        Khởi tạo cấu hình chèn lỗi.

        Args:
            checksum_fail_rate: Tỉ lệ gây lỗi checksum (0.0 đến 1.0).
            delay_range: Khoảng thời gian trễ ngẫu nhiên (tuple: (min_seconds, max_seconds)).
            crash_rate: Tỉ lệ giả lập crash tiến trình (0.0 đến 1.0).
        """
        self.checksum_fail_rate = checksum_fail_rate
        self.delay_range = delay_range
        self.crash_rate = crash_rate

    def inject_checksum(self, original_checksum: str) -> str:
        """
        Bơm checksum sai ngẫu nhiên nếu thỏa mãn tỷ lệ lỗi cấu hình.

        Args:
            original_checksum: Chuỗi checksum ban đầu hợp lệ.

        Returns:
            str: Mã lỗi 'ERR_CHECKSUM_FAILED' nếu bị bơm lỗi, ngược lại trả về original_checksum.
        """
        if random.random() < self.checksum_fail_rate:
            print("[FAULT] 💥 Đang bơm checksum SAI...")
            return "ERR_CHECKSUM_FAILED"
        return original_checksum

    def inject_delay(self) -> None:
        """
        Giả lập trễ ngẫu nhiên trong khoảng delay_range để kiểm thử cơ chế Timeout.
        """
        min_delay, max_delay = self.delay_range
        if max_delay > min_delay:
            delay_time = random.uniform(min_delay, max_delay)
            if delay_time > 0:
                print(f"[FAULT] ⏳ Giả lập trễ {delay_time:.3f} giây...")
                time.sleep(delay_time)

    def simulate_crash(self, position_message: str = "") -> None:
        """
        Giả lập tiến trình bị chết đột ngột (Hard kill / Crash).

        Args:
            position_message: Thông điệp vị trí hoặc ngữ cảnh xảy ra sự cố giả lập.
        """
        if random.random() < self.crash_rate:
            print(f"[FAULT] 💀 TIẾN TRÌNH BỊ ĐỨT ĐỘT NGỘT TẠI: {position_message}")
            sys.stdout.flush()
            os._exit(1)  # Thoát ngay lập tức, không chạy các khối finally/cleanup
