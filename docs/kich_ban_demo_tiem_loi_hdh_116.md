# Kịch bản video demo: Tiêm lỗi và đối chiếu trace — HDH-116

> **Môn học:** Hệ điều hành  
> **Đề tài:** Mô Phỏng & Hiện Thực Trao Đổi Dữ Liệu Giữa Process (IPC)  
> **Phạm vi phân đoạn (`HDH-116`):** Luồng bơm lỗi (`Fault Injection`), cơ chế bắt ngoại lệ (`Exception Handling` / `Guard` / `Rollback`) và ghi nhận dữ liệu đối soát qua `Trace Logger`.  
> **Thời lượng tiêu chuẩn:** `02:00` (120 giây)

---

## 🎯 Mục tiêu kỹ thuật cần chứng minh
1. **Bơm lỗi chủ động (Fault Injection):** Kích hoạt lỗi từ file kịch bản mẫu riêng **`data/input/demo_fault_hdh116.csv`** (cột `simulate_error`: `DELAY`, `CHECKSUM`) và các kịch bản lỗi biên/tranh chấp tài nguyên (`Buffer Overflow/Underflow`, `Payload > 100 ký tự`, `Invalid CSV`).
2. **Bắt ngoại lệ & Cô lập sự cố (Exception Handling):**
   - Tầng **GUI (`SimulationController` + `PyQt6`)** không bị đóng băng (`freeze`) nhờ tách luồng thực thi qua `QThreadPool` (`_IPCStep`) và điều phối bước chạy bằng `QTimer`. Khi bộ đệm đầy/rỗng, GUI ghi nhận trạng thái **`BLOCKED`** rồi **chuyển ngay sang bước kế tiếp** (không tự retry); với lỗi **`CHECKSUM`** và **`Payload > 100 ký tự`**, gói tin lỗi bị chặn/cô lập và mô phỏng tiếp tục chạy hết kịch bản.
   - Tầng **Core IPC** kiểm tra hợp lệ ngay tại cổng vào (`Guard`), trả về `IPCResult(status='ERROR')` hoặc `IPCResult(status='BLOCKED')`, thực hiện **Rollback Semaphore** (khi tranh chấp mutex ở chế độ worker) và giải phóng `Mutex` đúng thứ tự qua `try...finally` để chống `Deadlock`.
3. **Truy vết & Đối soát 2 tầng Log (GUI Trace CSV & Core Trace Log):**
   - **Tầng GUI:** Bảng Trace Log hiển thị trực quan và xuất ra **file CSV 9 cột theo từng bước (step)** (`timestamp`, `step_id`, `process`, `action`, `mechanism`, `status`, `latency_ms`, `detail` và trạng thái bộ đệm).
   - **Tầng Core:** Hàm `log_trace()` tự động ghi các vi sự kiện với dấu thời gian nano giây (`time.perf_counter_ns()`) ra file **`data/output/trace_execution.csv`** (3 cột: `timestamp_ns`, `event_name`, `details`). Đối chiếu kết quả với bảng expected/actual và phạm vi kiểm chứng trong **`docs/bao_cao_ipc.md`, Mục 4.1**; không suy ra tính đúng đắn chỉ từ trace.

---

## 📄 Dữ liệu kịch bản mẫu dùng trong Demo (`data/input/demo_fault_hdh116.csv`)

Sử dụng bộ dữ liệu 8 bước được lưu riêng tại **`data/input/demo_fault_hdh116.csv`** để kích hoạt tuần tự từ thao tác thường $\rightarrow$ trễ `DELAY` $\rightarrow$ tràn bộ đệm (`Buffer Capacity = 3`) $\rightarrow$ lỗi `CHECKSUM` $\rightarrow$ lỗi biên vượt quá 100 ký tự:

```csv
id,action,sender,receiver,message,delay_ms,priority,simulate_error
1,PRODUCE,Producer_1,Buffer,"Msg 01: Normal data",50,0,NONE
2,PRODUCE,Producer_1,Buffer,"Msg 02: Delayed packet",150,0,DELAY
3,PRODUCE,Producer_2,Buffer,"Msg 03: Fill slot 3",50,0,NONE
4,PRODUCE,Producer_2,Buffer,"Msg 04: Trigger Buffer Full",50,0,NONE
5,CONSUME,Buffer,Consumer_1,"",50,0,NONE
6,PRODUCE,Producer_1,Buffer,"Msg 05: Corrupted payload",50,0,CHECKSUM
7,PRODUCE,Producer_2,Buffer,"Msg 06: Payload exceeds maximum limit of 100 characters to test core guard protection mechanism right at entry!",50,0,NONE
8,CONSUME,Buffer,Consumer_2,"",50,0,NONE
```

---

## 🎥 Kịch bản chi tiết từng phân cảnh (Storyboard & Voice-over)

### Phân cảnh 1: Thiết lập & Bơm lỗi chủ động (Fault Injection)
* **Thời lượng:** `00:00 – 00:40`
* **Thao tác thực hiện trên màn hình:**
  1. Mở file kịch bản mẫu **`data/input/demo_fault_hdh116.csv`** trong VS Code, chỉ rõ cấu trúc 8 cột (`id, action, sender, receiver, message, delay_ms, priority, simulate_error`).
  2. Highlight các dòng kịch bản bơm lỗi:
     - Lỗi `simulate_error = DELAY` (giả lập độ trễ truyền nhận tiến trình `150ms` được điều phối bởi `QTimer`).
     - Lỗi `simulate_error = CHECKSUM` (giả lập sai lệch mã kiểm tra toàn vẹn dữ liệu).
     - Lỗi biên `Payload > 100 ký tự` và chuỗi lệnh `PRODUCE` liên tiếp vượt quá `Buffer Capacity` để ép trạng thái tràn bộ đệm.
  3. Chuyển sang cửa sổ **PyQt6 Desktop GUI** (`python src/main.py`):
     - Nhấn **Chọn file** $\rightarrow$ chọn `data/input/demo_fault_hdh116.csv` $\rightarrow$ nhấn **Kiểm tra**.
     - Thiết lập cơ chế **Shared Memory**, đặt `Buffer Capacity = 3`, sau đó nhấn **Bắt đầu**.
* **Lời thoại thuyết minh (Voice-over):**
  > "Tiếp theo, tôi sẽ trình diễn ca kiểm thử bơm lỗi chủ động (Fault Injection) và cơ chế truy vết đối soát của hệ thống. Tại file kịch bản mẫu `demo_fault_hdh116.csv`, chúng tôi cấu hình các tình huống sự cố thông qua cột `simulate_error`, bao gồm bơm độ trễ `DELAY` và làm sai lệch mã kiểm tra `CHECKSUM`, kết hợp với các ca lỗi biên như gói tin vượt quá 100 ký tự và kịch bản ép tràn bộ đệm với dung lượng 3 ô nhớ. Trên giao diện PyQt6, khi nhấn **Kiểm tra**, trình phân tích `csv_parser` sẽ xác thực cấu trúc file ở luồng nền, đảm bảo bắt chính xác các lỗi định dạng nếu có mà không làm sập ứng dụng trước khi bước vào mô phỏng."

---

### Phân cảnh 2: Hệ thống bắt ngoại lệ & Cơ chế bảo vệ đồng bộ
* **Thời lượng:** `00:40 – 01:25`
* **Thao tác thực hiện trên màn hình:**
  1. Quan sát trực quan trên **MemorySlotsWidget** và bảng log GUI khi mô phỏng chạy qua các bước lỗi:
     - **Tình huống 1 – Tràn bộ đệm (`Buffer Overflow`):** Khi cả 3 slot nhớ đã ở trạng thái `OCCUPIED`, `SimulationController` gọi Core với `timeout=0.0` (non-blocking), ghi nhận bước `PRODUCE` thứ 4 ở trạng thái **`BLOCKED`** rồi **tự động chuyển sang bước tiếp theo** mà không làm treo luồng giao diện.
     - **Tình huống 2 – Lỗi `CHECKSUM` và Payload > 100 ký tự:** Khi gặp gói tin lỗi `CHECKSUM` (tầng Core kích hoạt `FAULT_CHECKSUM` / gắn cờ `ERR_CHECKSUM_FAILED`) hoặc gói tin vượt quá 100 ký tự (bị tầng `Guard` chặn đứng ngay tại cổng vào với `IPCResult(status='ERROR')`), gói tin vi phạm bị chặn lại an toàn và hệ thống tiếp tục chạy hết các bước còn lại.
* **Lời thoại thuyết minh (Voice-over):**
  > "Khi mô phỏng chạm tới các điểm tiêm lỗi, cơ chế bắt ngoại lệ của hệ thống lập tức kích hoạt để cô lập sự cố. Cụ thể: khi 3 ô nhớ đã đầy, `SimulationController` thực thi non-blocking, ghi nhận bước ghi tiếp theo ở trạng thái `BLOCKED` rồi chuyển ngay sang bước kế tiếp thay vì chạy busy-wait gây nghẽn CPU; nhờ kiến trúc tách luồng worker `_IPCStep` khỏi giao diện qua `QThreadPool`, luồng PyQt6 vẫn phản hồi mượt mà, không hề bị treo. Tiếp đó, với lỗi `CHECKSUM` và gói tin vượt ngưỡng 100 ký tự, tầng Guard và kiểm tra toàn vẹn tại Core IPC lập tức chặn đứng gói tin vi phạm, đồng thời thực hiện Rollback Semaphore (trong chế độ worker tranh chấp) và giải phóng Mutex Lock đúng thứ tự qua `try...finally` để ngăn chặn tuyệt đối Deadlock."

---

### Phân cảnh 3: Trace Logger ghi nhận & Xuất dữ liệu đối soát Oracle
* **Thời lượng:** `01:25 – 02:00`
* **Thao tác thực hiện trên màn hình:**
  1. Chỉ vào **Bảng nhật ký sự kiện (Trace Log)** ngay trên giao diện GUI, highlight các bước đã chạy (bao gồm bước `BLOCKED` và các bước bị chặn lỗi `ERROR`).
  2. Nhấn nút **Xuất Trace CSV** trên giao diện GUI để lưu **file báo cáo 9 cột theo từng bước (step)**, sau đó mở file xuất ra để kiểm tra các thông số (`timestamp`, `step_id`, `process`, `action`, `mechanism`, `status`, `latency_ms`, `detail` kèm trạng thái `Mutex`, `Empty`, `Full`).
  3. Mở tiếp file **`data/output/trace_execution.csv`** trong VS Code — giải thích rõ đây là **file log do tầng Core tự động ghi ngầm** với 3 cột chuẩn (`timestamp_ns`, `event_name`, `details`), zoom vào các vi sự kiện mức nano giây (`WAIT_EMPTY`, `FAULT_CHECKSUM`, `LOCK_ACQUIRE`, `LOCK_RELEASE`).
  4. Mở **`docs/bao_cao_ipc.md`, Mục 4.1** (hoặc chạy lệnh `python3 tests/test_boundary.py` trên Terminal) để đối chiếu expected/actual với kết quả thực tế.
* **Lời thoại thuyết minh (Voice-over):**
  > "Để phục vụ kiểm chứng, giao diện có trace theo từng bước và Core có log sự kiện riêng. Hai log này giúp lần theo hoạt động, còn expected/actual và test là căn cứ đánh giá kết quả. Báo cáo Mục 4 nêu rõ các ca đã kiểm chứng và các giới hạn chưa được xác nhận; không kết luận rằng mọi trường hợp đều được bảo đảm chỉ từ trace."

---

## 🛠️ Bảng ánh xạ kỹ thuật với Source Code

| Tình huống lỗi trong Demo | Module xử lý trong Source Code | Hành vi & Trạng thái trả về | Ghi nhận trên Trace Log (GUI & Core) |
| :--- | :--- | :--- | :--- |
| **File CSV sai cấu trúc / rỗng** | `src/utils/csv_parser.py`<br>`src/utils/csv_reader.py` | Bắt ngoại lệ đọc file ở luồng nền, hiển thị mã `INVALID_CSV`, `INVALID_DATA`, `FILE_READ_ERROR`. | Không khởi chạy mô phỏng, bảo vệ trạng thái khởi tạo sạch. |
| **Trễ tiến trình (`DELAY`)** | `src/gui/simulation_controller.py`<br>`src/core/shared_memory.py` | `QTimer` điều phối độ trễ `delay_ms` ở tầng giao diện để không làm đóng băng UI và không tính vào `latency_ms` của IPC. | GUI CSV (9 cột): ghi nhận bước hoàn tất cùng `latency_ms` thực tế của Core.<br>Core log (3 cột): ghi khoảng cách `timestamp_ns`. |
| **Tràn / Rỗng bộ đệm (`Overflow`/`Underflow`)** | `src/core/shared_memory.py`<br>`src/gui/simulation_controller.py` | Core trả về `IPCResult(status='BLOCKED')` (và Rollback Semaphore nếu trượt Mutex ở worker); GUI ghi nhận `BLOCKED` rồi chuyển ngay sang bước kế tiếp. | GUI CSV (9 cột): ghi trạng thái `BLOCKED` ở step tương ứng.<br>Core log (3 cột): `WAIT_EMPTY`, `WAIT_FULL`, `MUTEX_BLOCKED`. |
