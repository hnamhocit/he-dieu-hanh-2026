<section class="cover">
  <div class="eyebrow">BÁO CÁO ĐỒ ÁN · HỆ ĐIỀU HÀNH · 2026</div>
  <div class="cover-rule"></div>
  <h1>OS_IPC_09</h1>
  <h2>Mô phỏng trao đổi dữ liệu giữa các tiến trình bằng Shared Memory và Message Queue</h2>
  <p class="cover-subtitle">Có ghi vết, kiểm chứng kết quả và mô phỏng lỗi</p>
  <div class="cover-meta">
    <p><b>Môn học</b><span>Hệ điều hành</span></p>
    <p><b>Sản phẩm</b><span>Ứng dụng Desktop GUI · Python · PyQt6</span></p>
    <p><b>Nhóm</b><span>5 thành viên · kế hoạch 8 tuần</span></p>
    <p><b>Ngày tổng hợp</b><span>02/12/2026</span></p>
  </div>
  <div class="abstract">
    <h3>Tóm tắt</h3>
    <p>Đề tài xây dựng ứng dụng desktop PyQt6 mô phỏng Shared Memory với bộ đệm vòng và Message Queue theo FIFO/ưu tiên. Người dùng nạp CSV, cấu hình buffer, xem dữ liệu và trạng thái đồng bộ, theo dõi trace rồi xuất CSV. Shared Memory dùng mutex và hai semaphore đếm; Message Queue dùng monitor, khóa và hai condition variable. Kiểm chứng tập trung vào thứ tự FIFO/ưu tiên, buffer đầy/rỗng, payload, CSV, DELAY/CHECKSUM và trace. Báo cáo phân biệt mô phỏng trong một tiến trình Python với IPC thật của OS. Số liệu kiểm thử/benchmark là bằng chứng đã lưu, gắn commit và môi trường; lượt tổng hợp này không chạy lại bộ test. Source chưa có CPU scheduler/PCB hiển thị hoặc cơ chế phục hồi crash sau 300 ms.</p>
  </div>
  <p class="cover-footer">Tài liệu tổng hợp từ source code, tài liệu thiết kế và bằng chứng trong repository.</p>
</section>

# Mục lục

- [Mục 1. Bối cảnh và mô hình bài toán](#mục-1-bối-cảnh-và-mô-hình-bài-toán)
- [Mục 2. Thuật toán và cơ chế hoạt động](#mục-2-thuật-toán-và-cơ-chế-hoạt-động)
- [Mục 3. Kiến trúc, dữ liệu và cài đặt](#mục-3-kiến-trúc-dữ-liệu-và-cài-đặt)
- [Mục 4. Kiểm chứng và trực quan hóa](#mục-4-kiểm-chứng-và-trực-quan-hóa)
- [Mục 5. Hiệu năng, độ phức tạp và giới hạn](#mục-5-hiệu-năng-độ-phức-tạp-và-giới-hạn)
- [Mục 6. Quản lý nhóm và đóng góp](#mục-6-quản-lý-nhóm-và-đóng-góp)
- [Mục 7. Kết luận, nguồn tham khảo và phụ lục](#mục-7-kết-luận-nguồn-tham-khảo-và-phụ-lục)

---

# Mục 1. Bối cảnh và mô hình bài toán

## 1.1. Bối cảnh

Các tiến trình thường cần trao đổi dữ liệu trong khi vẫn phải bảo toàn thứ tự, tính toàn vẹn và quyền truy cập đồng thời. Shared Memory cho các bên dùng chung một vùng đệm và cần cơ chế đồng bộ riêng. Message Queue đóng gói thông điệp thành đơn vị độc lập, có thể áp dụng FIFO hoặc thứ tự ưu tiên. Hai cơ chế tạo ra các lựa chọn khác nhau về đồng bộ, chi phí sao chép, độ phức tạp và khả năng quan sát.

Đồ án chọn bài toán Producer–Consumer làm mô hình minh họa. Ứng dụng có thể chạy kịch bản trên Shared Memory bounded buffer hoặc Message Queue; người học quan sát dữ liệu đi vào, đi ra, trạng thái đầy/rỗng, kết quả từng thao tác và các lỗi được mô phỏng.

## 1.2. Mô hình, giả định và phạm vi

- Mỗi dòng CSV là một bước có `id`, `action`, `sender`, `receiver` và các trường dữ liệu tùy chọn. Thứ tự thực thi là thứ tự dòng trong CSV.
- Producer thực hiện `PRODUCE`/`SEND`; Consumer thực hiện `CONSUME`/`RECEIVE`. Tên tác nhân là định danh dùng trong trace, không phải PID của tiến trình hệ điều hành.
- Shared Memory được mô hình bằng mảng Python có dung lượng cố định, con trỏ vòng và các primitive `threading`. Message Queue được mô hình bằng danh sách gói tin, `threading.Lock` và condition variable.
- GUI chạy các bước CSV tuần tự; mỗi thao tác Core được chuyển sang worker để UI không phải chờ trực tiếp. Các bài kiểm thử tải có thể tạo nhiều Python thread.
- Đây là mô phỏng ở user space trong cùng một tiến trình Python. Ứng dụng không gọi `shm_open`, `mmap`, POSIX message queue hoặc Windows IPC thật; không đo chi phí chuyển kernel hay context switch của các OS process.
- GUI dùng thao tác non-blocking (`timeout=0`). Khi buffer đầy/rỗng, bước được ghi `BLOCKED` rồi bộ chạy chuyển sang dòng tiếp theo, không tự retry. API Core có thêm chế độ chờ hữu hạn/vô hạn; đó là đường chạy khác với bộ điều phối GUI.
- Pipe chưa được hỗ trợ trong bộ chạy. Message Queue không lọc hàng đợi theo trường `receiver`; trường này được giữ làm metadata.

## 1.3. Mục tiêu và kết quả mong đợi

Sản phẩm hướng tới một GUI desktop, tách giao diện khỏi lõi thuật toán, đọc CSV có kiểm tra, hiển thị trạng thái, xuất trace và cung cấp bằng chứng kiểm thử có thể tái lập. Kết quả mong đợi là dữ liệu nhận khớp dữ liệu gửi ở các bước thành công; thứ tự FIFO/ưu tiên đúng quy tắc; dữ liệu không bị ghi đè khi đầy; đọc rỗng không làm sập chương trình; payload quá giới hạn bị Core từ chối; và các biến đồng bộ trong snapshot nhất quán với dung lượng buffer.

Đề tài không tuyên bố mô phỏng đầy đủ CPU scheduler, PCB của OS, preemption hoặc chuyển trạng thái Running/Ready/Waiting của tiến trình thật. Đây là phạm vi cần giữ rõ khi trình bày với giảng viên.

# Mục 2. Thuật toán và cơ chế hoạt động

## 2.1. Shared Memory: bounded buffer vòng

Vùng đệm có `capacity = N`, mảng `buffer[N]`, con trỏ ghi `in_ptr`, con trỏ đọc `out_ptr` và số phần tử `count`. Sau mỗi thao tác thành công, con trỏ tương ứng cập nhật theo modulo `N`. Bộ đếm đồng bộ khởi tạo `empty=N`, `full=0`; mutex bảo vệ đoạn găng cập nhật ô nhớ và con trỏ.

**Producer (mô tả):**

```text
kiểm tra payload; nếu dài hơn 100 ký tự thì trả ERROR
chiếm empty theo timeout
nếu không có ô trống: trả BLOCKED (hoặc hết hạn theo chế độ gọi)
chiếm mutex theo timeout
nếu không lấy được mutex: release(empty) để rollback; trả BLOCKED
try:
    buffer[in_ptr] = item
    in_ptr = (in_ptr + 1) mod N
    count = count + 1
finally:
    release(mutex)
release(full)
trả SUCCESS
```

**Consumer:**

```text
chiếm full theo timeout
nếu không có dữ liệu: trả BLOCKED (hoặc hết hạn theo chế độ gọi)
chiếm mutex theo timeout
nếu không lấy được mutex: release(full) để rollback; trả BLOCKED
try:
    item = buffer[out_ptr]
    buffer[out_ptr] = None
    out_ptr = (out_ptr + 1) mod N
    count = count - 1
finally:
    release(mutex)
release(empty)
trả item và SUCCESS
```

Thứ tự lấy semaphore đếm trước mutex giúp tránh giữ mutex trong lúc chờ buffer. Nếu lấy được semaphore nhưng không lấy được mutex, rollback trả token để tránh thất thoát. Khóa được nhả trong `finally`.

## 2.2. Message Queue: monitor, FIFO và ưu tiên

Message Queue bảo vệ danh sách bằng một mutex dùng chung với hai condition variable `not_full` và `not_empty`. Điều kiện được kiểm tra trong vòng `while` sau mỗi lần thức dậy để xử lý cả việc wake-up không bảo đảm điều kiện vẫn đúng.

```text
SEND(packet, timeout):
    kiểm tra timeout, trường packet và payload
    lock monitor
    while queue đầy:
        timeout=0 -> trả BLOCKED
        timeout hữu hạn -> chờ đến hạn, hết hạn trả TIMEOUT
        timeout=None -> chờ đến khi có chỗ
    gán sequence tăng dần
    FIFO: append(packet)
    Priority: chèn theo priority giảm dần; cùng mức thì sequence tăng dần
    notify(not_empty)
    unlock monitor

RECEIVE(timeout):
    lock monitor
    while queue rỗng:
        timeout=0 -> trả BLOCKED
        timeout hữu hạn -> chờ đến hạn, hết hạn trả TIMEOUT
        timeout=None -> chờ đến khi có tin
    lấy packet đầu hàng đợi
    notify(not_full)
    unlock monitor
    trả packet
```

Priority càng lớn thì lấy càng sớm. `sequence` làm quy tắc phụ: hai gói cùng priority được lấy theo thứ tự vào hàng. Message Queue kiểm tra dữ liệu đầu vào, giới hạn payload mặc định 100 ký tự, và trả `IPCResult` với các trạng thái `SUCCESS`, `BLOCKED`, `TIMEOUT` hoặc `ERROR`.

## 2.3. Bất biến và tiêu chí đúng

Với Shared Memory, các điều kiện kiểm tra chính là:

\[
0 \leq count \leq N, \qquad empty + full = N,
\]

\[
in\_ptr = (out\_ptr + count) \bmod N.
\]

Mutex phải được nhả sau mọi đường đi đã chiếm khóa. Khi thao tác bị từ chối, nội dung buffer, con trỏ và count không được cập nhật sai. Với Message Queue, số phần tử không vượt `capacity`; FIFO giữ thứ tự chèn; priority lấy gói có priority cao hơn trước; tie-breaking giữ FIFO.

## 2.4. Liên hệ với hệ điều hành

Shared Memory thực trong OS thường ánh xạ cùng vùng trang vào không gian địa chỉ của các tiến trình và đồng bộ bằng primitive liên tiến trình. Message Queue của OS có hàng đợi do kernel quản lý và ranh giới thông điệp. Phiên bản đồ án thay các tài nguyên đó bằng cấu trúc Python và khóa trong một tiến trình. Vì vậy phần học thuật trong báo cáo dùng lý thuyết OS để giải thích trade-off; các số đo trong Mục 5 chỉ mô tả bản mô phỏng.

# Mục 3. Kiến trúc, dữ liệu và cài đặt

## 3.1. Kiến trúc phần mềm

```text
MainWindow (PyQt6, UI thread)
    ├── CSVLoader (worker) ──> CSVParser / CSVReader
    ├── SimulationController (QTimer, trạng thái phiên)
    │       └── _IPCStep (QRunnable / QThreadPool)
    │               └── SharedMemory hoặc MessageQueue (Core)
    ├── BufferSlots / biểu đồ / Trace Log
    └── BenchmarkTab ──> worker đo Core

Core ──> trace_execution.csv (timestamp_ns, event_name, details)
GUI ──> Trace CSV (9 cột theo bước)
```

`MainWindow` quản lý trạng thái giao diện và phát tín hiệu đến `SimulationController`. Controller dùng QTimer để lập lịch delay của kịch bản và phát lại frame; `_IPCStep` gọi Core trên QThreadPool, sau đó trả snapshot qua Qt signal. GUI không gọi widget từ worker. Lớp `IPCManager` và `ProcessDescriptor` tồn tại trong source nhưng không được GUI hiện tại dùng để lập lịch phiên mô phỏng.

Các module chính: `src/core/shared_memory.py`, `src/core/message_queue.py`, `src/core/ipc_interface.py`, `src/gui/main_window.py`, `src/gui/simulation_controller.py`, `src/gui/widgets.py`, `src/gui/benchmark_tab.py`, `src/utils/csv_parser.py` và `src/utils/csv_reader.py`.

## 3.2. Giao diện và tương tác

GUI có hai tab: **Mô phỏng IPC** và **Benchmark & Analysis**. Tab mô phỏng gồm nạp CSV, cấu hình cơ chế/dung lượng/ưu tiên, hai thẻ Producer–Consumer, các ô buffer, biểu đồ mức sử dụng, thống kê nhanh và bảng trace. Bộ điều khiển có Start, Pause/Tiếp tục và Reset. Trace GUI có 9 trường: `#`, `Timestamp`, `Step`, `Process`, `Action`, `Mechanism`, `Status`, `Latency (ms)`, `Detail`.

Animation là phát lại snapshot được Core thu thập trước đó; thời gian animation không giữ mutex và không tính vào latency Core. `DELAY` trong CSV được lập lịch ở QTimer. Bước `BLOCKED` được ghi nhận và bỏ qua; nếu cần hành vi chờ/đánh thức, phải chạy API Core ở chế độ blocking riêng, không diễn giải animation GUI như OS scheduler.

![Giao diện chính khi ứng dụng sẵn sàng](hinh_anh/giao_dien_chinh.png)

## 3.3. Định dạng CSV và xử lý lỗi

| Cột | Bắt buộc | Quy tắc |
| --- | :---: | --- |
| `id` | Có | Số nguyên dương, duy nhất trong file. |
| `action` | Có | `PRODUCE`, `CONSUME`, `SEND` hoặc `RECEIVE`. |
| `sender`, `receiver` | Có | Không rỗng sau khi trim. |
| `message` | Không | Mặc định chuỗi rỗng; phải rỗng với `CONSUME`/`RECEIVE`. |
| `delay_ms` | Không | Mặc định 0; parser giới hạn 0–2.147.483.647. |
| `priority` | Không | Mặc định 0; parser giới hạn 0–5. Chỉ có ý nghĩa với Message Queue. |
| `simulate_error` | Không | `NONE`, `DELAY`, `CHECKSUM`; mặc định `NONE`. |

Parser dùng UTF-8-SIG, strict CSV và chấp nhận thứ tự cột linh hoạt. Nó từ chối header thiếu/trùng/không hỗ trợ, bản ghi sai số ô, ID sai/trùng, action không hợp lệ và lỗi kiểu số. Payload dài hơn 100 ký tự không bị parser từ chối khi nạp file; Guard trong Core từ chối thao tác gửi tại thời điểm chạy với `ERROR`. Đây là điểm được phân biệt rõ trong báo cáo này.

Trace Core ghi `data/output/trace_execution.csv` với ba trường `timestamp_ns`, `event_name`, `details`. GUI xuất log theo bước với chín cột nêu trên; trạng thái đồng bộ và buffer được ghi trong `Detail`.

## 3.4. Cài đặt và chạy

Yêu cầu Python 3.10 trở lên, Git và các gói trong `requirements.txt` (PyQt6, matplotlib, pytest/pytest-cov, psutil).

```bash
git clone git@github.com:hnamhocit/he-dieu-hanh-2026.git
cd he-dieu-hanh-2026
python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python src/main.py
```

Chọn file CSV, bấm **Kiểm tra**, chọn Shared Memory hoặc Message Queue, đặt dung lượng và bấm **Start**. Khi hoàn tất có thể xuất Trace CSV. File `.exe` Windows được nhóm lưu tại liên kết Drive trong Mục 7; bằng chứng chạy trực tiếp được đính kèm ở Mục 4.

# Mục 4. Kiểm chứng và trực quan hóa

## 4.1. Phương pháp kiểm chứng

Kết quả được đối chiếu theo ba lớp: (1) unit/integration test của Core và parser; (2) kịch bản GUI có dữ liệu đầu vào cố định; (3) trace/snapshot và invariant sau mỗi thao tác. Một ca chỉ được khẳng định đạt khi có bằng chứng tương ứng; việc một method tồn tại trong source không thay thế kết quả chạy test.

| Ca | Expected | Actual/đánh giá từ source và bằng chứng lưu |
| --- | --- | --- |
| Ghi rồi đọc bình thường | Dữ liệu nguyên vẹn, thứ tự FIFO, buffer trở về rỗng | Có unit test Shared Memory/Message Queue và trace GUI; báo cáo kiểm thử repo sạch lưu kết quả mô phỏng CSV. |
| Buffer đầy | Không ghi đè dữ liệu; trả `BLOCKED` trong GUI | Unit test kiểm tra buffer đầy/capacity 1 và trạng thái `empty=0`; GUI ghi `BLOCKED`, chuyển bước kế tiếp. |
| Buffer rỗng | Không đọc dữ liệu không tồn tại; trả `BLOCKED` trong GUI | Unit test non-blocking xác nhận `full=0`; GUI không tự retry. API Core hỗ trợ chờ riêng nếu được gọi với timeout dương/None. |
| Capacity = 1 / wrap-around | Không sai con trỏ hoặc mất dữ liệu | Có ca boundary và kiểm tra circular buffer; con trỏ được cập nhật modulo capacity. |
| Payload 100/101 ký tự | 100 được chấp nhận; 101 bị Core Guard từ chối | `test_boundary.py` gọi trực tiếp Core; lỗi 101 là `ERROR`, không phải lỗi parser lúc nạp CSV. |
| CSV sai định dạng/rỗng | Không nạp dữ liệu một phần; UI báo lỗi, không crash | Có test parser/reader và GUI cho lỗi header, cú pháp, encoding, file bị xóa. |
| Priority và tie-breaking | Priority lớn ra trước; cùng mức giữ FIFO | Có test Message Queue và kịch bản `priority_demo.csv`; bằng chứng GUI báo nhận #2 rồi #1 khi ưu tiên 5 cao hơn 1. |
| DELAY/CHECKSUM | Có delay theo cấu hình; CHECKSUM trả `ERR_CHECKSUM_FAILED` | Được mô phỏng trong Core và có test; không đồng nghĩa với kiểm thử process crash. |
| Tải đồng thời và trace | Không mất cấu trúc log; kiểm tra timestamp và tải | Có `test_stress_fault.py` dùng 5 Producer/5 Consumer, 500 lượt gửi trong cùng tiến trình Python; đây là thread stress, không phải OS process stress. |
| Process crash và mở Mutex sau 300 ms | Cần có test cô lập crash và chứng minh khôi phục | **Chưa được xác nhận.** Không tính là ca PASSED trong báo cáo này. `FaultInjector.simulate_crash()` gọi `os._exit(1)`; không thấy watchdog 300 ms trong đường chạy hiện tại. |

## 4.2. Trace GUI và expected/actual

Một kịch bản Shared Memory đã lưu dùng buffer 2 ô và 7 bước: 5 `SUCCESS`, 2 `BLOCKED`; dữ liệu cuối vẫn thỏa `Empty + Full = Capacity = 2`. Bước gửi khi đầy và đọc khi rỗng không được retry. Kịch bản Message Queue ưu tiên có 4 bước, nhận tin priority 5 trước tin priority 1. Đây là bằng chứng về cách chạy tuần tự của GUI, không phải mô phỏng các tiến trình được OS scheduler đánh thức.

![Nạp và kiểm tra kịch bản CSV](hinh_anh/hinh_4_2_1_nap_kich_ban_csv.png)

![Tạm dừng để quan sát thao tác ghi](hinh_anh/hinh_4_2_2_tam_dung_thao_tac_ghi.png)

![Shared Memory đầy/rỗng và buffer quay vòng](hinh_anh/hinh_4_2_3_shared_memory_day_rong_quay_vong.png)

![Từ chối CSV không hợp lệ](hinh_anh/hinh_4_2_4_tu_choi_csv_khong_hop_le.png)

![Message Queue theo độ ưu tiên](hinh_anh/hinh_4_2_5_message_queue_uu_tien.png)

![Tab Benchmark và kết quả đo](hinh_anh/hinh_4_2_6_benchmark.png)

## 4.3. Bằng chứng kiểm thử đã lưu

Tài liệu Clean Repo Test ghi nhận tại commit `38a05f5fa2605d07a6ab3d438dc4e3e82d1dbb5b`, trên Windows `win32`, Python `3.14.2-final-0`: `pytest --cov=src --cov-report=term-missing` thu thập và chạy 151 test, tất cả đạt trong 38,42 giây; độ phủ tổng thể 88% trên 2.395 statements. Báo cáo đó cũng lưu ảnh khởi động GUI, mô phỏng CSV 7/7 bước và chạy bản `.exe` Windows.

Các số liệu trên là kết quả được ghi trong bằng chứng repository tại commit nêu trên; lượt ghép báo cáo này không chạy lại tests và không khẳng định chúng là kết quả của HEAD hiện tại. Một tài liệu cũ khác ghi 127 tests; báo cáo chính dùng kết quả Clean Repo Test có commit và ảnh terminal cụ thể, không trộn hai bộ số liệu.

![Kết quả chạy mô phỏng CSV trên Windows](hinh_anh/ket_qua_mo_phong_csv.png)

![Kết quả pytest và coverage được lưu](hinh_anh/ket_qua_pytest_coverage.png)

![Giao diện ứng dụng khởi động](hinh_anh/giao_dien_khoi_dong.png)

![Ứng dụng đóng gói chạy trên Windows](hinh_anh/ket_qua_chay_ban_exe_windows.png)

## 4.4. Đối chiếu sáu câu hỏi bắt buộc

| Câu | Nội dung cần trình bày | Vị trí và bằng chứng trong báo cáo |
| --- | --- | --- |
| Q1 | Bài toán, mô hình trạng thái, giả định và liên hệ process/IPC | Mục 1 nêu actors, bounded buffer, phạm vi mô phỏng; Mục 2 giải thích đồng bộ và giới hạn không tạo OS process. |
| Q2 | Thuật toán từng bước, pseudocode/flow | Mục 2 có Producer, Consumer, SEND, RECEIVE; trạng thái và thứ tự khóa. |
| Q3 | Bằng chứng đúng, test thường/biên/lỗi và expected/actual | Mục 4 có bảng ca kiểm chứng, trace, ảnh và phân biệt ca chưa xác nhận. |
| Q4 | Thiết kế chương trình, CSV, GUI và trực quan hóa | Mục 3 mô tả module, schema, luồng worker; Mục 4 có ảnh giao diện/buffer/trace. |
| Q5 | Chỉ số, độ phức tạp và trade-off | Mục 2.3, Mục 5 và ảnh bảng benchmark trong Mục 4.2. |
| Q6 | Kế hoạch, kiểm thử, giới hạn và đóng góp thành viên | Mục 4, Mục 5 và Mục 6. |

# Mục 5. Hiệu năng, độ phức tạp và giới hạn

## 5.1. Kết quả benchmark đã lưu

Tab Benchmark chạy 1.000 thông điệp, capacity 16, ba lần lặp cho mỗi cơ chế. Bảng dưới đây được chép từ sáu lần chạy hiển thị trong ảnh benchmark ở Mục 4.2:

| Cơ chế | Lần chạy | Throughput (msg/s) | Latency trung bình (ms) |
| --- | :---: | ---: | ---: |
| Shared Memory | 1 | 3.827,72 | 2,225 |
| Shared Memory | 2 | 3.858,38 | 2,295 |
| Shared Memory | 3 | 3.495,57 | 2,464 |
| Message Queue | 1 | 9.285,65 | 0,834 |
| Message Queue | 2 | 11.351,98 | 0,784 |
| Message Queue | 3 | 10.710,89 | 0,723 |

Phép đo trên Core mô phỏng theo lô FIFO, trong một worker và có tính chi phí trace; animation GUI không được tính. Vì vậy kết quả cho thấy đường chạy Python hiện tại, không chứng minh Message Queue của OS thật nhanh hơn Shared Memory. Message Queue ưu tiên ở giao diện chính khác với phép benchmark FIFO này. Có script benchmark Message Queue riêng được thiết kế cho payload 64 B–10 MB và 5 Producer/5 Consumer; kết quả sweep đó không nằm trong bảng benchmark GUI ở trên.

## 5.2. Độ phức tạp và trade-off

| Tiêu chí | Shared Memory mô phỏng | Message Queue mô phỏng |
| --- | --- | --- |
| Cấu trúc | Mảng vòng `N` ô, `in_ptr`, `out_ptr`, `count` | Danh sách `MessagePacket`, mutex và condition variables |
| Đồng bộ | Hai semaphore đếm + mutex; rollback khi lấy mutex thất bại | Monitor; `not_full`/`not_empty`; kiểm tra điều kiện bằng `while` |
| FIFO/ưu tiên | FIFO theo con trỏ; không có priority | FIFO hoặc priority; priority cao trước, tie FIFO |
| Chi phí thao tác Core | Produce/consume O(1), không tính snapshot | FIFO append O(1), nhưng `pop(0)` O(N); priority chèn tuyến tính O(N), lấy đầu cũng O(N) |
| Bộ nhớ | O(N); snapshot sao chép trạng thái O(N) | O(N) cho số gói tối đa; payload phụ thuộc kích thước dữ liệu |
| OS thật | Chưa dùng vùng nhớ liên tiến trình | Chưa dùng hàng đợi kernel; không có chi phí copy User↔Kernel |

Thực nghiệm nhỏ hiện tại có thể bị ảnh hưởng bởi Python, GIL, chi phí khóa, logger và cấu trúc danh sách. Không dùng các số liệu này để kết luận tốc độ phổ quát.

## 5.3. Giới hạn và hướng cải tiến

- Producer/Consumer là tác nhân mô phỏng trong một tiến trình; bài test tải sử dụng Python thread. GUI không có PCB runtime, ready queue, preemption, Gantt chart hoặc CPU scheduler.
- Khi `BLOCKED`, GUI chuyển sang bước kế tiếp và không retry. Màn hình không thể hiện một process thật ngủ trong hàng đợi OS rồi được đánh thức.
- Pipe chưa được triển khai; GUI chưa có nút Step và benchmark tab chưa có thao tác xuất bảng/biểu đồ riêng.
- Payload GUI bị giới hạn 100 ký tự. Benchmark nhiều kích thước payload nằm ở script Message Queue riêng, chưa có bộ so sánh đối xứng cùng payload cho hai cơ chế trong giao diện.
- Crash recovery 300 ms chưa có implementation/test xác nhận. `os._exit(1)` không phải cơ chế crash cô lập một worker trong cùng process.
- Hướng mở rộng: IPC thật qua `multiprocessing.shared_memory`/semaphore liên tiến trình và message queue OS; benchmark nhiều kích thước dữ liệu cho cả hai cơ chế; thêm scheduler/PCB visualization, wait-for graph và CI.

# Mục 6. Quản lý nhóm và đóng góp

## 6.1. Kế hoạch 8 tuần

| Tuần | Trọng tâm |
| :---: | --- |
| 1 | Tạo repository, quy trình Git; đặc tả Shared Memory/Message Queue; interface; wireframe, schema CSV, Test Plan và Oracle. |
| 2 | Trace logger, fault injection, thuật toán Shared Memory, parser và test biên. |
| 3 | Priority/tie-breaking, IPC Manager, Message Queue, GUI widgets, metrics và integration test. |
| 4 | Hoàn thiện thiết kế báo cáo, bắt đầu benchmark. |
| 5 | Stress test, benchmark, đối soát Oracle, tab Benchmark và GUI evidence. |
| 6 | Rà soát source, clean-repo test, đóng gói, demo, tổng duyệt và ghép báo cáo. |
| 7 | Kế hoạch: rà soát báo cáo, liên kết demo và chuẩn bị nộp. |
| 8 | Kế hoạch: ôn tập và bảo vệ. |

Tiến độ và commit được tổng hợp theo tài liệu phân công trong repository. Tài liệu đó ghi nhóm có 5 thành viên và 68 task Jira đã hoàn thành; các tuần 7–8 là kế hoạch, không phải kết quả đã thực hiện.

## 6.2. Phân công và đóng góp

| Thành viên | Vai trò và phần việc chính |
| --- | --- |
| Nguyễn Hoàng Nam · 074207005137 | Trưởng nhóm; kiến trúc, interface, Shared Memory, IPC Manager, stress test; chuẩn hóa và hợp nhất báo cáo. |
| Lê Hải Đăng · 075207009780 | GUI PyQt6, CSV Parser, wireframe, nối GUI/Core, tab Benchmark, hướng dẫn và ảnh kiểm thử GUI. |
| Lương Hoài Sơn · 075207018633 | Message Queue, FIFO/Priority, timeout, tie-breaking, xử lý lỗi và stress benchmark MQ. |
| Đỗ Tường Minh · 001207064067 | Trace logger, Fault Injector, metrics, công cụ biểu đồ, kiểm thử repo sạch và demo lỗi. |
| Huỳnh Thị Khánh Ly · 075307015477 | Test Plan, dữ liệu, Oracle, test biên/tích hợp, đối chiếu Expected/Actual và đóng gói kiểm thử. |

Theo quy trình nhóm, công việc dùng Jira và GitHub, phát triển trên nhánh tính năng và review qua pull request. Các liên kết commit/PR được lưu trong lịch sử repository; báo cáo này giữ vai trò bản hợp nhất cho giảng viên, còn log Jira/GitHub là nguồn đối chiếu đóng góp.

## 6.3. Tự đánh giá

Nhóm nhận diện các rủi ro chính: race/deadlock, GUI bị block, xung đột khi nhiều người sửa cùng repo, thiếu thư viện trên máy khác, trễ tiến độ và link demo không truy cập được. Các biện pháp gồm dùng semaphore trước mutex và rollback, non-blocking trong GUI, pull request có review, `requirements.txt`, clean-repo test và kiểm tra link trước khi nộp. Crash recovery 300 ms từng được ghi như rủi ro chấp nhận; báo cáo hiện tại hạ mức kết luận xuống **chưa xác nhận bằng source/test**.

# Mục 7. Kết luận, nguồn tham khảo và phụ lục

## 7.1. Kết luận

Nhóm đã xây dựng sản phẩm desktop mô phỏng Shared Memory và Message Queue với input CSV, GUI trực quan, trace theo bước, Core trace, kiểm tra payload, priority queue và benchmark. Phần đồng bộ hóa cho phép phân tích bounded buffer, monitor, overflow/underflow, thứ tự ưu tiên, rollback và bất biến dữ liệu. Bằng chứng repository ghi nhận kiểm thử repo sạch 151/151 test đạt, coverage 88% tại commit được nêu ở Mục 4.3.

Kết quả phải được hiểu đúng phạm vi: đây là mô phỏng user-space trong một process Python, không phải IPC kernel giữa hai process độc lập. Hướng cải tiến có giá trị nhất là hiện thực IPC thật, thêm mô hình trạng thái process/scheduler vào GUI và thay các tuyên bố crash recovery chưa kiểm chứng bằng một ca test cô lập có thể tái lập.

## 7.2. Tài liệu tham khảo

1. A. Silberschatz, P. B. Galvin, G. Gagne, *Operating System Concepts*, 10th ed., Wiley, 2018. Chương 3 và 6–7.
2. A. S. Tanenbaum, H. Bos, *Modern Operating Systems*, 4th ed., Pearson, 2014. Chương 2.
3. IEEE/The Open Group, *IEEE Std 1003.1-2017 (POSIX.1-2017)*, 2018. [POSIX Base Specifications](https://pubs.opengroup.org/onlinepubs/9699919799/).
4. M. Kerrisk, *The Linux Programming Interface*, No Starch Press, 2010. Chương 51–54.
5. R. H. Arpaci-Dusseau và A. C. Arpaci-Dusseau, *Operating Systems: Three Easy Pieces*, 2018. [OSTEP](https://pages.cs.wisc.edu/~remzi/OSTEP/).
6. E. W. Dijkstra, *Cooperating Sequential Processes*, EWD-123, 1965. [Bản chép](https://www.cs.utexas.edu/~EWD/transcriptions/EWD01xx/EWD123.html).
7. Python Software Foundation, [threading — Thread-based parallelism](https://docs.python.org/3/library/threading.html).
8. Riverbank Computing, [PyQt6 Reference Guide](https://www.riverbankcomputing.com/static/Docs/PyQt6/).

## 7.3. Khai báo sử dụng AI

Tài liệu đóng góp của nhóm ghi nhận ChatGPT, Claude và Gemini được dùng để giải thích khái niệm, gợi ý/rà soát source, hỗ trợ viết test và biên tập; Claude Code được dùng hỗ trợ đối chiếu Jira/GitHub và soạn một số phần báo cáo. Nhóm chịu trách nhiệm kiểm tra lại mã task, liên kết, số liệu và kết quả. Nội dung trong PDF này được tổng hợp từ source và tài liệu trong repository; các số liệu test được gắn với artifact/commit và không được tuyên bố là lượt chạy mới.

## 7.4. Liên kết sản phẩm và tái lập

| Nội dung | Liên kết |
| --- | --- |
| Repository | [github.com/hnamhocit/he-dieu-hanh-2026](https://github.com/hnamhocit/he-dieu-hanh-2026) |
| Jira | [HDH project](https://hnamhocit.atlassian.net/jira/software/projects/HDH/list) |
| Video demo | [Google Drive](https://drive.google.com/file/d/1MO8VAnc0wXfTMEOw5fXiKHfJdAIvnBSK/view?usp=sharing) |
| Bản Windows `.exe` | [Google Drive folder](https://drive.google.com/drive/folders/14hwbPLpyDXCkcFoKvYNo72GxU1Mn2aI6) |

```bash
python -m venv venv
pip install -r requirements.txt
python src/main.py
python -m unittest discover tests
# Hoặc: pytest -v -s --cov=src tests/
```

Các lệnh cuối là hướng dẫn tái lập, không phải kết quả chạy trong lần tổng hợp PDF này.

## 7.5. Phụ lục: bảng trường trace

**Trace theo bước từ GUI:** `#`, `Timestamp`, `Step`, `Process`, `Action`, `Mechanism`, `Status`, `Latency (ms)`, `Detail`.

**Trace vi sự kiện từ Core:** `timestamp_ns`, `event_name`, `details`. Các event có thể gồm `LOCK_ACQUIRE`, `WRITE_SLOT`, `READ_SLOT`, `LOCK_RELEASE`, `WAIT_EMPTY`, `WAIT_FULL`, `ENQUEUE`, `DEQUEUE` và `FAULT_CHECKSUM`.

**Trạng thái GUI:** `SUCCESS` thao tác xong; `BLOCKED` điều kiện chưa thỏa ở chế độ non-blocking; `ERROR` lỗi dữ liệu/operation; `TIMEOUT` có thể xuất hiện ở Core khi dùng timeout hữu hạn. Không suy ra từ một dòng `BLOCKED` rằng OS đã context-switch một process.

