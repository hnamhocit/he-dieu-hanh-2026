# Mô phỏng trao đổi dữ liệu bằng IPC

> **Môn học:** Hệ điều hành  
> **Đề tài:** Mô phỏng trao đổi dữ liệu theo cơ chế **Shared Memory** và **Message Queue**, có trace và mô phỏng lỗi (Fault Injection).
> **Nền tảng mục tiêu:** Desktop GUI (PyQt6 / Cross-platform)
> **Bản đóng gói chạy trực tiếp (Windows .exe):** [Tải OS_IPC_09_Simulator.exe](https://drive.google.com/drive/folders/14hwbPLpyDXCkcFoKvYNo72GxU1Mn2aI6)

## 🔗 Tài nguyên quan trọng

| Tài nguyên | Liên kết |
| --- | --- |
| Source code và lịch sử Git | [GitHub repository](https://github.com/hnamhocit/he-dieu-hanh-2026) |
| Báo cáo tóm tắt (Word, tối đa 10 trang) | [bao_cao_ipc_brief.docx](docs/bao_cao_ipc_brief.docx) |
| Báo cáo đầy đủ (PDF, 20 trang) | [bao_cao_ipc.pdf](docs/bao_cao_ipc.pdf) |
| Video báo cáo/demo | [Xem trên YouTube](https://youtu.be/7F7ulpxkKPk) |
| Bản chạy Windows | [Thư mục tải OS_IPC_09_Simulator.exe](https://drive.google.com/drive/folders/14hwbPLpyDXCkcFoKvYNo72GxU1Mn2aI6) |
| Kịch bản demo chi tiết | [demo/demo.md](demo/demo.md) |

---

## 📌 Mục lục
- [1. Hướng dẫn cài đặt & Khởi chạy nhanh (Quick Start)](#1-hướng-dẫn-cài-đặt--khởi-chạy-nhanh-quick-start)
- [2. Hướng dẫn kiểm thử (Testing)](#2-hướng-dẫn-kiểm-thử-testing)
- [3. Tổng quan đề tài & Yêu cầu kỹ thuật](#3-tổng-quan-đề-tài--yêu-cầu-kỹ-thuật)
- [4. Công nghệ (Tech Stack) & Cấu trúc thư mục](#4-công-nghệ-tech-stack--cấu-trúc-thư-mục)
- [5. Thiết kế kiến trúc & Tính năng cốt lõi](#5-thiết-kế-kiến-trúc--tính-năng-cốt-lõi)
- [6. Định dạng dữ liệu I/O (CSV Specification)](#6-định-dạng-dữ-liệu-io-csv-specification)
- [7. Tính đúng & Kiểm chứng (Verification)](#7-tính-đúng--kiểm-chứng-verification)
- [8. Đo lường & Benchmark hiệu năng](#8-đo-lường--benchmark-hiệu-năng)
- [9. Quy trình làm việc nhóm (Workflow)](#9-quy-trình-làm-việc-nhóm-workflow)

---

## 1. Hướng dẫn cài đặt & Khởi chạy nhanh (Quick Start)

### 1.1. Yêu cầu tiên quyết
- **Hệ điều hành:** Windows 10/11, Linux (Ubuntu/Fedora), hoặc macOS
- **Python:** Phiên bản **3.10+** (khuyến nghị 3.11+)
- **Git:** Quản lý mã nguồn

### 1.2. Các bước cài đặt môi trường
1. **Clone repository:**
   ```bash
   git clone git@github.com:hnamhocit/he-dieu-hanh-2026.git
   cd he-dieu-hanh-2026
   ```

2. **Khởi tạo và kích hoạt môi trường ảo (Virtual Environment):**
   - Trên Windows:
     ```cmd
     python -m venv venv
     .\venv\Scripts\activate
     ```
   - Trên Linux / macOS:
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Cài đặt các thư viện phụ thuộc:**
   ```bash
   pip install -r requirements.txt
   ```

### 1.3. Khởi chạy ứng dụng Desktop GUI
```bash
python src/main.py
```

![Giao diện chính](docs/hinh_anh/giao_dien_chinh.png)

Giao diện ứng dụng PyQt6 được thiết kế chuẩn mực theo Wireframe với 4 phân khu chức năng:
1. **Nạp & Kiểm tra kịch bản CSV (CSV Input):** Nhấn **Chọn file** để nạp file từ `data/input/*.csv`. Nhấn **Kiểm tra** để đọc và xác thực dữ liệu ở luồng nền; bắt lỗi hiển thị mã chi tiết (`INVALID_DATA`, `FILE_READ_ERROR`, `INVALID_CSV`).
2. **Cấu hình tham số:** Chọn cơ chế IPC (`Shared Memory`, `Message Queue`), dung lượng bộ đệm (`Buffer Capacity`), và checkbox kích hoạt chế độ **Hàng đợi ưu tiên (Priority Queue)** khi chọn Message Queue.
3. **Khối trực quan hóa bộ nhớ động (Memory Slots Visualization):** Trực quan hóa từng ô nhớ của Circular Buffer theo thời gian thực với các trạng thái màu sắc (`EMPTY`, `OCCUPIED`, `LOCKED`, `READING`, `WRITING`), cùng vị trí con trỏ ghi (`in_ptr`) và đọc (`out_ptr`).
4. **Bảng nhật ký sự kiện & Điều khiển mô phỏng (Trace Log & Controls):** Điều khiển tiến trình chạy (**Bắt đầu**, **Tạm dừng**, **Tiếp tục**, **Reset**), bảng Trace hiển thị chi tiết trạng thái từng bước và cho phép xuất toàn bộ lịch sử ra file CSV.

---

## 2. Hướng dẫn kiểm thử (Testing)

Dự án cung cấp sẵn kịch bản chạy thử nghiệm Terminal độc lập và bộ test case tự động toàn diện:

### 2.1. Chạy nhanh kịch bản mô phỏng Terminal (Không cần cài thư viện ngoài)
- **Shared Memory Bounded Buffer:** Chạy Producer/Consumer đồng thời, hiển thị Trace Log và đối chiếu kết quả:
  ```bash
  python3 tests/console_shm_test.py
  ```
- **Message Queue Monitor States:** Giả lập kiểm tra trạng thái đầy/rỗng, non-blocking dequeue và blocking Producer khi hàng đợi đầy:
  ```bash
  python3 tests/test_ipc_console.py
  ```

### 2.2. Chạy kịch bản kiểm thử lỗi biên (Boundary Tests & Guard Protection)
Kiểm tra Buffer capacity = 1, payload rỗng `""`, payload chạm ngưỡng cực đại 100 ký tự, tầng Guard chặn gói tin vượt biên 101 ký tự và tie-breaking FIFO:
```bash
python3 tests/test_boundary.py
```

### 2.3. Chạy kịch bản kiểm thử tải cao & Trace Log Integrity (Stress Test)
Kiểm tra áp lực 500 gói tin đồng thời (5 Producers, 5 Consumers), đo tính đơn điệu tăng dần của timestamp và độ toàn vẹn không bị race condition của file log:
```bash
python3 tests/test_stress_fault.py
```

### 2.4. Chạy toàn bộ Unit Tests với `unittest`
```bash
python3 -m unittest discover tests
```

### 2.5. Chạy kiểm thử tự động & đo độ phủ mã nguồn với `pytest`
```bash
pytest -v -s --cov=src tests/
```

---

## 3. Tổng quan đề tài & Yêu cầu kỹ thuật

### 3.1. Tổng quan đề tài
Đồ án mô phỏng hai cơ chế IPC trong bài toán Producer–Consumer:
1. **Shared Memory:** Bounded buffer vòng được đồng bộ bằng hai semaphore đếm (`empty`, `full`) và mutex.
2. **Message Queue:** Hàng đợi thông điệp hỗ trợ FIFO và ưu tiên, đồng bộ bằng mutex cùng condition variables.

**Mục tiêu trọng tâm:**
- Xây dựng ứng dụng **Desktop GUI**; thao tác Core chạy qua worker để giao diện tiếp tục phản hồi.
- Trực quan hóa dữ liệu truyền nhận dạng hoạt ảnh (**Animation**) trên widget ô nhớ chuyên dụng.
- Cung cấp trace theo bước ở GUI và trace sự kiện có timestamp nano giây ở Core; mô phỏng các tình huống Buffer Full/Empty, Checksum và Delay.
- Đối chiếu expected/actual bằng unit, integration, boundary và stress tests cùng các kịch bản CSV cố định.

### 3.2. Yêu cầu kỹ thuật & Ràng buộc bắt buộc

| Hạng mục | Quy định chi tiết |
| :--- | :--- |
| **Loại ứng dụng** | **Desktop GUI chạy đa nền tảng** (PyQt6). **CẤM Web App**, không chỉ làm console đơn thuần. |
| **Ngôn ngữ** | Python (3.10+). **Bắt buộc tách rời tầng logic thuật toán khỏi tầng UI** (UI Thread không bao giờ bị freeze). |
| **Dữ liệu I/O** | - **Input:** Nhập từ file `.csv` kịch bản mô phỏng (validate dữ liệu nghiêm ngặt, input lỗi/rỗng không được crash).<br>- **Output:** Hiển thị trực tiếp trên GUI và xuất file log trace chi tiết ra `.csv`. |
| **Tính đúng & kiểm chứng** | - Đối chiếu kết quả với thuật toán, invariant và test cases.<br>- Báo cáo expected/actual cho thao tác thường, buffer đầy/rỗng, wrap-around, priority/tie-breaking, CSV và payload. |
| **Đo lường & Kiểm thử** | - Đầy đủ Unit Test, Integration Test, Stress Test.<br>- Đảm bảo kiểm chứng tính bất biến hệ thống: $Empty + Full = Capacity$. |

---

## 4. Công nghệ (Tech Stack) & Cấu trúc thư mục

### 4.1. Chốt công nghệ (Tech Stack)

| Thành phần | Công nghệ lựa chọn | Ghi chú & Lý do chọn |
| :--- | :--- | :--- |
| **Ngôn ngữ** | **Python (3.10+)** | Cú pháp rõ ràng, hỗ trợ đầy đủ các module IPC chuẩn (`threading`, `queue`, `time`). |
| **Giao diện (GUI)** | **PyQt6** | Bộ công cụ Desktop GUI mạnh mẽ, hỗ trợ custom widget, layout linh hoạt và phân tách luồng qua `QTimer` / `pyqtSignal`. |
| **Mô phỏng & Đồ họa** | **Custom MemorySlotsWidget** | Widget chuyên dụng hiển thị trạng thái các ô nhớ Shared Memory và con trỏ in/out theo thời gian thực. |
| **Định dạng dữ liệu** | **Module `csv` chuẩn** | Đọc cấu hình/kịch bản test từ file `.csv` và xuất toàn bộ lịch sử trace log ra `.csv`. |
| **Kiểm thử (Testing)** | **unittest / pytest** | Thực thi unit, integration, boundary và stress tests. |

### 4.2. Cấu trúc thư mục dự án

```text
he-dieu-hanh-2026/
├── .gitignore                  # Bộ lọc file chuẩn cho dự án Python
├── requirements.txt            # Danh sách thư viện phụ thuộc (PyQt6, pytest, pytest-cov)
├── MEMBER_WORKFLOW.md          # Quy chuẩn Git & Jira workflow cho thành viên
├── README.md                   # Tài liệu tổng quan & hướng dẫn dự án
│
├── src/                        # Mã nguồn chính của ứng dụng
│   ├── core/                   # Tầng Logic IPC độc lập hoàn toàn khỏi GUI
│   │   ├── __init__.py         # Module export & Trace Logger đa luồng
│   │   ├── ipc_interface.py    # Interface IIPCMechanism & IPCResult (HDH-22)
│   │   ├── shared_memory.py    # Circular Buffer, Mutex & Semaphore, Rollback (HDH-24, HDH-86)
│   │   ├── message_queue.py    # Message Queue FIFO/Priority, Monitor Pattern (HDH-14, HDH-27, HDH-88)
│   │   └── fault_injector.py   # Module chèn lỗi mô phỏng (Delay, Checksum, Crash) (HDH-83)
│   ├── gui/                    # Tầng Giao diện PyQt6
│   │   ├── main_window.py      # Cửa sổ chính tích hợp layout, controls & Priority checkbox
│   │   ├── simulation_controller.py # Bộ điều phối mô phỏng theo frame và QTimer
│   │   ├── widgets.py          # Custom widget MemorySlotsWidget và bảng Trace
│   │   └── styles.py           # Định dạng CSS giao diện
│   ├── utils/                  # Module hỗ trợ I/O
│   │   ├── csv_parser.py       # Trình phân tích & kiểm tra định dạng CSV (hỗ trợ simulate_error)
│   │   └── csv_reader.py       # Bộ đọc CSV tầng thấp
│   └── main.py                 # Điểm khởi chạy ứng dụng GUI (Entrypoint)
│
├── docs/                       # Tài liệu đặc tả kỹ thuật, thuật toán & báo cáo
│   ├── bao_cao_ipc.md          # Bản nguồn có thể chỉnh sửa
│   ├── bao_cao_ipc.pdf         # Báo cáo hoàn chỉnh để đọc/nộp
│   ├── Clean_Repo_Test_Report.md # Bằng chứng kiểm thử tại commit đã ghi trong báo cáo
│   ├── kich_ban_demo_tiem_loi_hdh_116.md # Kịch bản video demo tiêm lỗi và trace
│   ├── cau_hoi_van_dap_hdh_122.md # Bộ câu hỏi ôn bảo vệ đồ án
│   ├── shared_memory_spec.md   # Đặc tả tham khảo Shared Memory
│   ├── test_plan.md            # Kế hoạch kiểm thử
│   └── hinh_anh/               # Ảnh giao diện, wireframe và bằng chứng trực quan
│       ├── giao_dien_chinh.png
│       ├── giao_dien_khoi_dong.png
│       ├── ket_qua_mo_phong_csv.png
│       ├── ket_qua_pytest_coverage.png
│       ├── ket_qua_chay_ban_exe_windows.png
│       ├── wireframe_giao_dien_ipc.drawio
│       └── hinh_4_2_1_nap_kich_ban_csv.png ... hinh_4_2_6_benchmark.png
│
├── data/
│   ├── input/                  # File dữ liệu kịch bản đầu vào (.csv)
│   │   ├── sample_messages.csv
│   │   ├── sample_config.csv
│   │   ├── test_slots.csv
│   │   ├── test_slots_edges.csv
│   │   └── priority_demo.csv   # Kịch bản Message Queue ưu tiên (dùng cho Hình 4.2-5)
│   └── output/                 # File log trace chi tiết (.csv) được sinh ra khi chạy
│       ├── trace_execution.csv
│       └── trace_log_boundary.csv
│
└── tests/                      # Bộ kiểm thử tự động
    ├── console_shm_test.py     # Mô phỏng Shared Memory đa luồng và ghi trace
    ├── test_ipc_console.py     # Mô phỏng Console Message Queue Monitor states
    ├── test_shared_memory.py   # Unit test kiểm chứng Circular Buffer & Invariants
    ├── test_message_queue.py   # Unit test kiểm chứng Message Queue & Priority
    ├── test_boundary.py        # Test case kiểm tra trường hợp lỗi biên & Guard 100 ký tự
    ├── test_stress_fault.py    # Kịch bản kiểm thử tải cao 500 gói tin & Toàn vẹn Log
    ├── test_csv_parser.py      # Test case kiểm tra parser kịch bản (kèm simulate_error)
    ├── test_csv_reader.py      # Test case kiểm tra bộ đọc CSV an toàn
    ├── test_simulation_controller.py # Test bộ điều phối simulation & Priority mode
    └── test_main_window.py     # Offscreen GUI tests cho layout & controls
```

---

## 5. Thiết kế kiến trúc & Tính năng cốt lõi

### 5.1. Sơ đồ kiến trúc phân tầng (Decoupled Architecture)

```
+-------------------------------------------------------------+
|                      PyQt6 Desktop GUI                      |
|  - MemorySlotsWidget (Trực quan hóa Circular Buffer)        |
|  - Bảng điều khiển (Cấu hình, nạp CSV, nút Play/Pause/Reset)|
|  - Bảng Log Trace thời gian thực                            |
+------------------------------▲------------------------------+
                               │ pyqtSignal / Slots (Non-blocking)
+------------------------------▼------------------------------+
|             SimulationController (QObject / QTimer)         |
|  - Điều phối kịch bản bước từng bước, phát lại snapshot     |
|  - Ghi nhận trạng thái nghẽn BLOCKED không làm treo UI      |
+------------------------------▲------------------------------+
                               │ Gọi hàm Core IPC
+------------------------------▼------------------------------+
|                    Core IPC & Logic Layer                   |
|  +---------------------------+  +-------------------------+ |
|  |       Shared Memory       |  |      Message Queue      | |
|  | (Mutex, Semaphores Empty/ |  | (Monitor Lock +         | |
|  |  Full, Modulo Pointers)   |  |  Condition Variables)   | |
|  +---------------------------+  +-------------------------+ |
|  - Fault Injector: DELAY, CHECKSUM, Simulation Errors       |
|  - Trace Engine: Ghi nhận vi sự kiện nano giây ra CSV       |
+-------------------------------------------------------------+
```

### 5.2. Các tính năng cốt lõi
1. **Đa cơ chế IPC:** Chuyển đổi linh hoạt giữa Shared Memory và Message Queue.
2. **Animation mượt mà:** Trực quan hóa trạng thái từng slot nhớ (`EMPTY`, `OCCUPIED`, `LOCKED`, `READING`, `WRITING`) và con trỏ `in_ptr`, `out_ptr`.
3. **Trace Log Engine:** Mỗi hành động (`PRODUCE/SEND`, `CONSUME/RECEIVE`, `LOCK_ACQUIRE`, `LOCK_RELEASE`, `WAIT_EMPTY`, `WAIT_FULL`) đều được gán timestamp nano giây, trạng thái bộ đệm và biến đồng bộ.
4. **Xử lý ngoại lệ & Tiêm lỗi mô phỏng (Fault Injection):**
   - **Buffer Full (Overflow):** Đẩy dữ liệu khi bộ đệm đầy $\rightarrow$ chuyển sang trạng thái `BLOCKED` tại Semaphore empty.
   - **Buffer Empty (Underflow):** Đọc dữ liệu khi bộ đệm rỗng $\rightarrow$ chuyển sang trạng thái `BLOCKED` tại Semaphore full.
   - **Chống Deadlock:** Tuân thủ phân cấp khóa nghiêm ngặt và cơ chế Rollback Semaphore khi tranh chấp Mutex.
   - **Chống Starvation:** Hàng đợi đánh thức công bằng FIFO (Fair Queuing).
   - **Mô phỏng lỗi:** Bơm độ trễ (`DELAY`) và mô phỏng từ chối gói có mã kiểm tra sai (`CHECKSUM`, trả về `ERR_CHECKSUM_FAILED`).

---

## 6. Định dạng dữ liệu I/O (CSV Specification)

### 6.1. Dữ liệu đầu vào (`data/input/*.csv`)
File kịch bản định nghĩa danh sách các thông điệp và tiến trình tham gia mô phỏng truyền nhận:

| Cột | Kiểu dữ liệu | Bắt buộc | Mô tả & Ví dụ |
| :--- | :--- | :---: | :--- |
| `id` | `int` | Có | Mã định danh thông điệp / bước thực thi duy nhất (> 0), ví dụ: `1`, `2`. |
| `action` | `string` | Có | Hành vi tiến trình: `PRODUCE`/`CONSUME` (Shared Memory); `SEND`/`RECEIVE` (Message Queue). |
| `sender` | `string` | Có | Tên tiến trình gửi / thực hiện hành vi, ví dụ: `Producer_1`, `P1`. |
| `receiver` | `string` | Có | Tên tiến trình nhận, ví dụ: `Consumer_1`, `Buffer`. |
| `message` | `string` | Tùy chọn | Nội dung thông điệp truyền nhận (ví dụ: `"Hello IPC"`). Để trống khi là lệnh đọc. |
| `delay_ms` | `int` | Không | Độ trễ giả lập trước khi thực hiện thao tác (ms, mặc định `0`). |
| `priority` | `int` | Không | Độ ưu tiên gói tin (0 đến 5; áp dụng cho **Message Queue**). |
| `simulate_error` | `string` | Không | Loại lỗi giả lập: `NONE`, `DELAY`, `CHECKSUM`. |

> [!NOTE]
> **Giới hạn độ dài Payload:** Hệ thống quy định kích thước tin nhắn tối đa là **100 ký tự**. Nếu gói tin vượt quá 100 ký tự, tầng Guard tại Core IPC sẽ từ chối an toàn ngay từ cổng vào (`status='ERROR'`), bảo vệ bộ nhớ không bị ghi đè.

**Ví dụ nội dung file `data/input/sample_messages.csv`:**
```csv
id,action,sender,receiver,message,delay_ms,priority,simulate_error
1,PRODUCE,Process_A,Buffer,"Hello from Process A",50,0,NONE
2,CONSUME,Buffer,Process_B,"",30,0,NONE
3,PRODUCE,Process_A,Buffer,"Shared data block alpha",100,2,NONE
4,CONSUME,Buffer,Process_C,"",80,0,NONE
5,PRODUCE,Process_B,Buffer,"Corrupted checksum msg",20,1,CHECKSUM
```

### 6.2. Dữ liệu đầu ra Trace Log (`data/output/trace_execution.csv`)
Ghi vết vi sự kiện chính xác theo tầng nano giây phục vụ kiểm chứng và đánh giá:

| Cột | Kiểu dữ liệu | Mô tả |
| :--- | :--- | :--- |
| `timestamp_ns` | `int` | Dấu thời gian nano giây độ chính xác cao (`time.perf_counter_ns()`). |
| `event_name` | `string` | Tên vi sự kiện (`LOCK_ACQUIRE`, `WRITE_SLOT`, `READ_SLOT`, `WAIT_EMPTY`, `ENQUEUE`, `DEQUEUE`, `FAULT_CHECKSUM`,...). |
| `details` | `string` | Chi tiết thao tác (tiến trình, vị trí slot nhớ, giá trị con trỏ, trạng thái). |

---

## 7. Tính đúng & Kiểm chứng (Verification)

Kết quả được đối chiếu bằng unit/integration tests, ca biên, stress test và kịch bản CSV cố định. Các nhóm ca gồm thao tác thường, buffer đầy/rỗng, capacity 1 và wrap-around, FIFO/priority, payload 100/101 ký tự, CSV lỗi và DELAY/CHECKSUM. Báo cáo expected/actual, giới hạn của từng kết luận và bằng chứng đã lưu nằm trong [báo cáo chính](docs/bao_cao_ipc.md#mục-4-kiểm-chứng-và-trực-quan-hóa).

GUI ở chế độ non-blocking ghi `BLOCKED` rồi chuyển bước; đây không phải bằng chứng rằng một OS process đã chờ và được đánh thức. Cơ chế phục hồi crash sau 300 ms chưa được xác nhận, nên không được tính là ca đạt.

---

## 8. Đo lường & Benchmark hiệu năng

Benchmark giao diện chạy 1.000 thông điệp, buffer 16, ba lần mỗi cơ chế. Bảng số liệu và giới hạn phép đo được trình bày ở Mục 5.1 của [báo cáo chính](docs/bao_cao_ipc.md#mục-5-hiệu-năng-độ-phức-tạp-và-giới-hạn). Đây là kết quả của mô phỏng Python trong một worker; không dùng để kết luận Message Queue của OS thật nhanh hơn Shared Memory.

---

## 9. Quy trình làm việc nhóm (Workflow)

Thành viên dự án tuân thủ nghiêm ngặt quy trình Git & Jira được quy định tại **[MEMBER_WORKFLOW.md](MEMBER_WORKFLOW.md)**:

- **1 Jira Task = 1 Feature Branch = 1 Pull Request**.
- Nhánh cơ sở: luôn xuất phát từ `develop`.
- Định dạng nhánh: `feature/<JIRA-ID>-<short-name>`.
- Mọi thay đổi đều phải qua Pull Request và được Review trước khi merge vào `develop`.
