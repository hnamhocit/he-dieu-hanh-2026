import concurrent.futures
import os
import sys
import time
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

# Đảm bảo import được src khi chạy độc lập
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.core.message_queue import MessagePacket, MessageQueue
from src.core import init_trace_logger

# Cấu hình giả lập tải cao
NUM_PRODUCERS = 5
NUM_CONSUMERS = 5
MESSAGES_PER_PRODUCER = 100  # Tổng cộng 500 gói tin được xử lý liên tục
QUEUE_CAPACITY = 20


def simulated_producer(queue: MessageQueue, producer_id: int):
    """Tiến trình Producer tạo tải và chèn lỗi ngẫu nhiên."""
    errors_pool = ["NONE", "CHECKSUM", "DELAY", "NONE", "NONE"]  # 40% tỉ lệ lỗi ngẫu nhiên công kích hệ thống

    for i in range(MESSAGES_PER_PRODUCER):
        msg_id = producer_id * 1000 + i
        error_type = errors_pool[msg_id % len(errors_pool)]

        # Đóng gói gói tin kèm kịch bản lỗi
        packet = MessagePacket(
            id=msg_id,
            sender=f"Producer_{producer_id}",
            receiver="Consumer_Worker",
            message=f"Tải cao - Gói tin dữ liệu mẫu thứ {i}",
            simulate_error=error_type,
            priority=msg_id % 5,
        )

        # Tiến hành đẩy vào hàng đợi (Thao tác này kích hoạt Fault Injector & Trace Logging bên trong core)
        queue.produce(packet, process_id=packet.sender, timeout=2.0)
        time.sleep(0.0005)


def simulated_consumer(queue: MessageQueue, consumer_id: int):
    """Tiến trình Consumer liên tục lấy tin và ghi nhận phản hồi lỗi."""
    success_count = 0

    for _ in range(MESSAGES_PER_PRODUCER):
        # Đọc dữ liệu ra với timeout ngắn để hứng lỗi DELAY/TIMEOUT
        res = queue.consume(process_id=f"Consumer_{consumer_id}", timeout=0.1)
        if res.success:
            success_count += 1
    return success_count


def run_stress_test(queue_type="message_queue"):
    """Chạy kịch bản 500 tin nhắn đồng thời giữa 5 Producers và 5 Consumers.
    
    Args:
        queue_type: Loại queue để test ("message_queue" hoặc "shared_memory")
    """
    if queue_type == "message_queue":
        stress_queue = MessageQueue(capacity=QUEUE_CAPACITY, is_priority=True)
    else:
        from src.core.shared_memory import SharedMemory
        stress_queue = SharedMemory(capacity=QUEUE_CAPACITY)
    start_stress_time = time.perf_counter()

    with concurrent.futures.ThreadPoolExecutor(max_workers=NUM_PRODUCERS + NUM_CONSUMERS) as executor:
        producer_futures = [executor.submit(simulated_producer, stress_queue, i) for i in range(NUM_PRODUCERS)]
        consumer_futures = [executor.submit(simulated_consumer, stress_queue, i) for i in range(NUM_CONSUMERS)]
        for future in producer_futures:
            future.result()
        delivered = sum(future.result() for future in consumer_futures)

    duration = time.perf_counter() - start_stress_time
    total_msgs = NUM_PRODUCERS * MESSAGES_PER_PRODUCER
    throughput = delivered / duration if duration > 0 else 0
    
    print(f"\n⚡ Kết quả kiểm thử tải cao:")
    print(f"- Gói nhận thành công: {delivered}/{total_msgs} lượt gửi")
    print(f"- Thời gian thực thi: {duration:.2f} giây") 
    print(f"- Throughput: {throughput:.2f} msg/giây")



def verify_timestamp_accuracy(log_file_path):
    """Kiểm tra độ chính xác của Timestamp: Phải đơn điệu tăng dần và không lệch pha quá mức."""
    print("\n[CHECK 1] 🔴 Đang kiểm tra độ chính xác của Timestamp...")
    assert os.path.exists(log_file_path), f"❌ LỖI: Không tìm thấy file log tại: {log_file_path} để kiểm tra."

    timestamps = []
    with open(log_file_path, "r", encoding="utf-8") as f:
        header = f.readline().strip()
        assert "timestamp_ns" in header, f"❌ LỖI: Header file log không chứa cột timestamp_ns (nhận: {header})"
        for line in f:
            clean_line = line.strip()
            if not clean_line:
                continue
            parts = clean_line.split(",")
            try:
                ts = int(parts[0])
                timestamps.append(ts)
            except (ValueError, IndexError):
                continue

    assert len(timestamps) > 0, "❌ LỖI: Không trích xuất được timestamp định dạng số từ file log."

    # Kiểm tra tính đơn điệu (Monotonicity): Nhật ký sự kiện phải theo đúng trình tự thời gian
    is_monotonic = all(timestamps[i] <= timestamps[i + 1] for i in range(len(timestamps) - 1))
    max_gap_sec = (
        max([timestamps[i + 1] - timestamps[i] for i in range(len(timestamps) - 1)]) / 1e9
        if len(timestamps) > 1
        else 0
    )

    assert is_monotonic, "❌ LỖI: Timestamp trong log bị đảo lộn, không theo trình tự thời gian!"
    print(f"✅ Đạt: Timestamp log đảm bảo thứ tự đơn điệu tăng dần ({len(timestamps)} mẫu). Khoảng giãn cách lớn nhất: {max_gap_sec:.6f} giây.")


def verify_log_integrity(log_file_path):
    """Kiểm tra tính toàn vẹn của File Log khi bị tranh chấp ghi tải cao (Race Condition)."""
    print("\n[CHECK 2] 🔴 Đang kiểm tra tính toàn vẹn của File Log...")
    assert os.path.exists(log_file_path), f"❌ LỖI: Không tìm thấy file log tại: {log_file_path} để kiểm tra."

    corrupted_lines = 0
    total_lines = 0

    with open(log_file_path, "r", encoding="utf-8") as f:
        header = f.readline()
        for line in f:
            clean_line = line.strip()
            if not clean_line:
                continue
            total_lines += 1
            parts = clean_line.split(",")
            # Mỗi dòng CSV phải có ít nhất 2 phần tử (timestamp_ns, event_name)
            if len(parts) < 2 or not parts[0].isdigit():
                corrupted_lines += 1

    assert total_lines > 50, f"❌ LỖI: Số dòng log ghi nhận quá ít ({total_lines}), không phản ánh đúng tải cao."
    assert corrupted_lines == 0, f"❌ LỖI: File log bị vỡ cấu trúc! Phát hiện {corrupted_lines}/{total_lines} dòng bị hỏng dữ liệu."
    print(f"✅ Đạt: File log toàn vẹn hoàn toàn. Tổng số {total_lines} dòng log ghi nhận trơn tru, không có hiện tượng Race Condition đè vỡ chữ.")


def run_and_verify_stress(queue_type="message_queue"):
    with TemporaryDirectory() as directory:
        log_file_path = os.path.join(directory, "trace_execution.csv")
        with patch("src.core.TRACE_FILE_PATH", log_file_path):
            init_trace_logger()
            run_stress_test(queue_type)
        verify_timestamp_accuracy(log_file_path)
        verify_log_integrity(log_file_path)


class TestStressFault(unittest.TestCase):
    """Kiểm tra tải cao và toàn vẹn file trace cho hai cơ chế."""

    def test_message_queue_stress(self):
        run_and_verify_stress("message_queue")

    def test_shared_memory_stress(self):
        run_and_verify_stress("shared_memory")


if __name__ == "__main__":
    run_and_verify_stress()
