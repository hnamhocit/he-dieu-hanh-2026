# MỤC 3.2 — MODULE MESSAGE QUEUE (ĐẶC TẢ KỸ THUẬT & THUẬT TOÁN)

> **Mã nhiệm vụ Jira:** `HDH-14` (Cơ chế hàng đợi FIFO/Priority & Đồng bộ), `HDH-15` (Khai báo module), `HDH-22` & `HDH-27` (Hiện thực lõi), `HDH-28` (Blocking/Non-blocking), `HDH-89` (Phân tích thuật toán)
> **Cơ chế IPC:** Hàng đợi thông điệp (Message Queue)
> **Mô hình đồng bộ:** Monitor Pattern (Mutex Lock + Condition Variables `not_full`, `not_empty`)
> **Phụ thuộc:** Tuân thủ Interface `IIPCMechanism` tại `src/core/ipc_interface.py`
> **Mốc đối chiếu:** mã nguồn `src/core/message_queue.py` (class `MessageQueue`, `MessagePacket`) và `src/core/ipc_interface.py`

---

## 3.2.1. Tổng quan module

Module Message Queue (`src/core/message_queue.py`) cho phép các tiến trình trao đổi dữ liệu gián tiếp qua một hàng đợi gói tin có sức chứa giới hạn, an toàn khi nhiều luồng chạy song song. Khác với Shared Memory (các tiến trình cùng đọc ghi một vùng nhớ), ở đây dữ liệu được đóng gói thành `MessagePacket` độc lập rồi mới xếp hàng.

| Thành phần | Vai trò |
| --- | --- |
| `MessagePacket` | Gói tin: `id`, `sender`, `receiver`, `message`, `delay_ms`, `priority`, `simulate_error`, `sequence` |
| `MessageQueue(capacity, is_priority)` | Hàng đợi lõi, kế thừa `IIPCMechanism`; chế độ FIFO hoặc Priority |
| `produce(item, process_id, timeout)` | Gửi gói tin vào hàng đợi |
| `consume(process_id, timeout)` | Lấy gói tin ra khỏi hàng đợi |
| `get_state()` | Chụp trạng thái cho GUI và kiểm chứng Oracle |

Hai chế độ sắp xếp hàng đợi:

- **FIFO (First-In, First-Out):** mặc định xử lý các gói tin theo đúng trình tự gửi đến, bảo đảm tính công bằng và minh bạch giữa các tiến trình.
- **Priority Queue:** khi bật cờ `is_priority=True`, gói tin có `priority` lớn hơn được lấy ra trước; cùng mức ưu tiên thì gói vào trước ra trước (chi tiết ở 3.2.2).

"Gửi/nhận có điều kiện" nghĩa là: gửi chỉ khi hàng đợi chưa đầy, nhận chỉ khi hàng đợi chưa rỗng. Nếu điều kiện chưa thỏa thì luồng chờ, trả về ngay hoặc hết hạn tùy tham số `timeout`. Hàng đợi không lọc gói tin theo trường `receiver`.

Mọi thao tác trả về `IPCResult` với trạng thái `SUCCESS`, `BLOCKED`, `TIMEOUT` hoặc `ERROR`. Module không ném ngoại lệ ra ngoài khi gửi hoặc nhận.

---

## 3.2.2. Cấu trúc dữ liệu

### Lớp `MessagePacket` (gói tin chuẩn)

| Thuộc tính | Kiểu dữ liệu | Mặc định | Ý nghĩa kỹ thuật |
| :--- | :--- | :---: | :--- |
| `id` | `int` | *Bắt buộc* | Định danh duy nhất của gói tin (> 0). |
| `sender` | `str` | *Bắt buộc* | Định danh tiến trình gửi (Producer). |
| `receiver` | `str` | *Bắt buộc* | Định danh tiến trình nhận đích (Consumer). |
| `message` | `str` | `""` | Nội dung payload của thông điệp. |
| `delay_ms` | `int` | `0` | Độ trễ giả lập trước khi gửi (ms). |
| `priority` | `int` | `0` | Mức độ ưu tiên (0 đến 5; số lớn hơn = ưu tiên cao hơn). |
| `simulate_error` | `str` | `"NONE"` | Loại lỗi giả lập (`NONE`, `DELAY`, `CHECKSUM`). |
| `mechanism` | `str` | `"MESSAGE_QUEUE"` | Định danh cơ chế truyền tin. |
| `timestamp` | `float` | `time.time()` | Mốc thời gian gói tin được khởi tạo. |
| `payload_size_bytes` | `int` | Tự động | Kích thước chuỗi payload tính theo bytes (`utf-8`). |
| `sequence` | `int` | Gán khi xếp hàng | Số thứ tự duy nhất, dùng để phân xử hòa ưu tiên. |

Mỗi `MessagePacket` có thêm trường `sequence`, được gán tại thời điểm gói tin thực sự vào hàng đợi (không phải lúc tạo gói tin).

### Lớp `MessageQueue`

| Thành phần | Kiểu | Vai trò |
|---|---|---|
| `_queue` | `list[MessagePacket]` | Danh sách luôn được giữ ở trạng thái đã sắp xếp. Phần tử đầu là gói tin sẽ được lấy ra kế tiếp |
| `_capacity` | `int` | Số gói tin tối đa (> 0) |
| `_seq_counter` | `int` | Bộ đếm tăng dần, chỉ thay đổi khi đang giữ mutex |
| `_is_priority` | `bool` | `False`: chế độ FIFO. `True`: chế độ Priority |
| `_mutex` | `threading.Lock` | Khóa nhị phân bảo vệ Critical Section của hàng đợi |
| `_not_full` | `threading.Condition(_mutex)` | Điều kiện "hàng đợi còn chỗ trống" (được notify bởi Consumer) |
| `_not_empty` | `threading.Condition(_mutex)` | Điều kiện "hàng đợi có dữ liệu" (được notify bởi Producer) |

### Quan hệ thứ tự

Gói tin `a` được lấy ra trước gói tin `b` khi khóa sắp xếp của `a` nhỏ hơn:

```
key(p) = ( -p.priority , p.sequence )
```

1. `priority` lớn hơn thì xếp trước (số lớn = ưu tiên cao).
2. Cùng `priority` thì `sequence` nhỏ hơn (vào trước) xếp trước, nghĩa là FIFO trong cùng mức ưu tiên.

Vì `sequence` là duy nhất nên không bao giờ có hai gói tin hòa nhau hoàn toàn, thứ tự lấy ra luôn xác định.

### Bất biến (invariants)

Các điều kiện sau luôn đúng mỗi khi mutex được nhả:

- `0 <= len(_queue) <= capacity`.
- `_queue` được sắp tăng dần theo `key`.
- Các `sequence` trong `_queue` đôi một khác nhau và `_seq_counter` lớn hơn tất cả chúng.
- Chế độ FIFO: mọi gói tin được thêm vào cuối nên thứ tự ra trùng thứ tự vào.

### Ví dụ xếp hàng theo ưu tiên

Dung lượng 4, chế độ Priority. Thứ tự gửi: gói 1 (P0), gói 2 (P2), gói 3 (P0), gói 4 (P2).

| Sau lệnh | `sequence` gán | Trạng thái hàng đợi (`buffer_state`) |
|---|---|---|
| SEND gói 1 (P0) | 0 | `[ID:1(P0)]` |
| SEND gói 2 (P2) | 1 | `[ID:2(P2), ID:1(P0)]` |
| SEND gói 3 (P0) | 2 | `[ID:2(P2), ID:1(P0), ID:3(P0)]` |
| SEND gói 4 (P2) | 3 | `[ID:2(P2), ID:4(P2), ID:1(P0), ID:3(P0)]` |

Thứ tự nhận: 2, 4, 1, 3. Cùng P2 thì gói 2 trước gói 4, cùng P0 thì gói 1 trước gói 3.

---

## 3.2.3. Mô hình đồng bộ: Monitor

```
mutex      : Lock                       -- bảo vệ _queue, _seq_counter
not_full   : Condition(mutex)           -- chờ khi hàng đợi đầy;  Consumer notify
not_empty  : Condition(mutex)           -- chờ khi hàng đợi rỗng; Producer notify
```

- Hai Condition dùng chung một mutex nhưng chờ hai điều kiện khác nhau, nên mỗi lần chỉ đánh thức đúng loại luồng cần thiết.
- Python thực hiện Monitor kiểu Mesa: sau khi được đánh thức, luồng phải lấy lại mutex và **kiểm tra lại điều kiện**. Vì vậy điều kiện chờ luôn viết bằng `WHILE`, không bao giờ bằng `IF`.

| Thành phần | Ai ngủ | Ai đánh thức |
| --- | --- | --- |
| `not_full` | Producer, khi hàng đợi đầy | Consumer, sau khi lấy 1 gói tin |
| `not_empty` | Consumer, khi hàng đợi rỗng | Producer, sau khi thêm 1 gói tin |

`wait()` nhả mutex và đưa luồng vào trạng thái ngủ. `notify()` đánh thức đúng một luồng đang chờ trên điều kiện đó, luồng này phải lấy lại mutex trước khi chạy tiếp. Tách thành hai Condition giúp Producer không đánh thức nhầm Producer khác và tránh đánh thức hàng loạt. `notify_all()` chỉ dùng trong `reset()`.

**Vì sao dùng `WHILE` thay vì `IF`:** sau khi tỉnh dậy, luồng phải kiểm tra lại điều kiện, vì luồng khác có thể đã chiếm mất chỗ trống hoặc gói tin, hoặc luồng tỉnh dậy giả (spurious wakeup).

### Quy ước tham số `timeout`

| `timeout` | Hành vi khi điều kiện chưa thỏa | Kết quả trả về |
|---|---|---|
| `0.0` | Không chờ, trả về ngay (non-blocking, dùng cho GUI) | `BLOCKED` ngay |
| `> 0.0` | Chờ tối đa `timeout` giây | `TIMEOUT` nếu hết hạn |
| `None` | Chờ vô hạn | Chỉ trả về khi thành công |
| Âm, NaN, sai kiểu | Không chạy | `ERROR` (`INVALID_TIMEOUT`) |

Lưu ý: docstring trong `ipc_interface.py` và `shared_memory.py` mô tả trường hợp hết hạn là `BLOCKED`, còn `message_queue.py` trả về `TIMEOUT`. Tài liệu này mô tả đúng theo code hiện tại của `message_queue.py`.

---

## 3.2.4. Mã giả thuật toán

### SEND (`produce`) — gửi có điều kiện

```
PROCEDURE SEND(item, pid, timeout):
    packet   <- NORMALIZE(item, pid)
    deadline <- (timeout = None) ? +INF : now() + timeout

    LOCK(mutex)
    WHILE size(queue) >= capacity DO              -- điều kiện gửi: còn chỗ trống
        IF timeout = 0 THEN
            UNLOCK(mutex)
            RETURN BLOCKED("queue full")
        remaining <- deadline - now()
        IF remaining <= 0 THEN
            UNLOCK(mutex)
            RETURN TIMEOUT
        mark pid as blocked producer
        WAIT(not_full, remaining)                 -- nhả mutex, ngủ; tỉnh dậy phải lấy lại mutex
    END WHILE
    unmark pid as blocked producer                -- code thực hiện trong khối finally

    packet.sequence <- seq_counter
    seq_counter     <- seq_counter + 1

    IF mode = PRIORITY THEN
        i <- chỉ số nhỏ nhất sao cho key(packet) < key(queue[i])
             (nếu không có thì i <- size(queue))
        INSERT(queue, i, packet)
    ELSE
        APPEND(queue, packet)

    NOTIFY(not_empty)                             -- đánh thức đúng 1 Consumer đang chờ
    UNLOCK(mutex)
    RETURN SUCCESS(packet)
```

### RECEIVE (`consume`) — nhận có điều kiện

```
PROCEDURE RECEIVE(pid, timeout):
    deadline <- (timeout = None) ? +INF : now() + timeout

    LOCK(mutex)
    WHILE size(queue) = 0 DO                      -- điều kiện nhận: có gói tin
        IF timeout = 0 THEN
            UNLOCK(mutex)
            RETURN BLOCKED("queue empty")
        remaining <- deadline - now()
        IF remaining <= 0 THEN
            UNLOCK(mutex)
            RETURN TIMEOUT
        mark pid as blocked consumer
        WAIT(not_empty, remaining)
    END WHILE
    unmark pid as blocked consumer

    packet <- REMOVE_FIRST(queue)                 -- gói tin ưu tiên cao nhất, vào sớm nhất
    NOTIFY(not_full)                              -- đánh thức đúng 1 Producer đang chờ
    UNLOCK(mutex)
    RETURN SUCCESS(packet)
```

Trong mã thật, vòng chờ nằm trong `try/finally` để luôn gỡ trạng thái "đang bị chặn", kể cả khi hết hạn. Mọi lỗi bất thường được bắt bởi lớp bao ngoài và trả về `ERROR`.

### Phương án đối chiếu: Mutex + Semaphore

```
PROCEDURE SEND_SEM(item):                  PROCEDURE RECEIVE_SEM():
    WAIT(empty)        -- chặn nếu đầy         WAIT(full)         -- chặn nếu rỗng
    LOCK(mutex)                                LOCK(mutex)
    chèn theo key(packet)                      packet <- REMOVE_FIRST(queue)
    UNLOCK(mutex)                              UNLOCK(mutex)
    SIGNAL(full)                               SIGNAL(empty)
                                               RETURN packet
```

Semaphore chỉ đếm số chỗ trống và số gói tin, nên việc sắp xếp theo ưu tiên vẫn phải làm trong vùng găng dưới mutex. Điều này không khác với phương án Monitor.

---

## 3.2.5. Xử lý ngoại lệ

Mọi tình huống không thể thực hiện ngay đều trả về `IPCResult` có mã lỗi trong `detail`, không làm treo hay làm sập chương trình.

| Tình huống | `status` | Mã trong `detail` |
| --- | --- | --- |
| Hàng đợi đầy, `timeout=0.0` | `BLOCKED` | `QUEUE_OVERFLOW` |
| Hàng đợi rỗng, `timeout=0.0` | `BLOCKED` | `QUEUE_UNDERFLOW` |
| Hết hạn khi gửi | `TIMEOUT` | `PRODUCE_TIMEOUT` |
| Hết hạn khi nhận | `TIMEOUT` | `CONSUME_TIMEOUT` |
| `timeout` âm, NaN, sai kiểu | `ERROR` | `INVALID_TIMEOUT` |
| `priority`, `delay_ms`, `message` sai kiểu; dict lỗi | `ERROR` | `INVALID_PACKET` |
| Payload dài hơn 100 ký tự | `ERROR` | Bị chặn bởi tầng Guard |
| Lỗi bất thường | `ERROR` | `PRODUCE_FAILED`, `CONSUME_FAILED` |

Khi hết hạn hoặc gặp lỗi, tiến trình được xóa khỏi `blocked_processes`, nên `get_state()` không hiển thị tiến trình đã bỏ cuộc.

Tie-breaking được giữ đúng khi nhiều Producer cùng gửi song song, khi Producer bị chặn được đánh thức, và khi cùng một đối tượng gói tin được gửi lại (module tạo bản sao trước khi gán `sequence`). Các trường hợp này đều có unit test trong `tests/test_message_queue.py`.

---

## 3.2.6. Snapshot trạng thái cho GUI và Oracle

Module cung cấp hàm `get_state()` trả về snapshot phục vụ GUI và kiểm chứng Oracle:

- `buffer`: danh sách ID hoặc dictionary tóm tắt các gói tin đang xếp hàng (ví dụ: `[ID:5(P2), ID:1(P0)]`).
- `count`: số lượng gói tin hiện có trong hàng đợi.
- `capacity`: sức chứa tối đa của hàng đợi.
- `is_full`: cờ boolean kiểm tra hàng đợi đã đầy hay chưa.
- `is_empty`: cờ boolean kiểm tra hàng đợi có rỗng hay không.
- `blocked_processes`: danh sách định danh các tiến trình đang bị chặn tại `_not_full` hoặc `_not_empty`.

---

## 3.2.7. Phân tích tính đúng đắn và chi phí

### Tính đúng đắn

- **Loại trừ tương hỗ:** mọi truy cập `_queue` và `_seq_counter` đều nằm giữa `LOCK(mutex)` và `UNLOCK(mutex)`. `WAIT` nhả mutex khi ngủ và lấy lại trước khi chạy tiếp.
- **Không tràn, không đọc rỗng:** điều kiện `size < capacity` (gửi) và `size > 0` (nhận) được kiểm tra khi đang giữ mutex, ngay trước khi thay đổi hàng đợi.
- **Không mất tín hiệu đánh thức:** `NOTIFY` luôn được gọi sau khi trạng thái đã đổi và khi vẫn giữ mutex. Dù luồng tỉnh dậy do `notify`, do hết hạn hay do thức giả (spurious wakeup), nó đều kiểm tra lại điều kiện ở đầu vòng `WHILE`, nên không bỏ sót gói tin hoặc chỗ trống.
- **Không deadlock:** thứ tự khóa luôn là `mutex` rồi mới đến khóa trạng thái chẩn đoán (`_state_lock`). `WAIT` chỉ được gọi khi không giữ `_state_lock`.
- **Công bằng trong cùng mức ưu tiên:** nhờ `sequence`, hai gói cùng `priority` luôn ra theo thứ tự vào.

### Rủi ro đói tài nguyên (starvation)

Ưu tiên ở đây là của gói tin, không phải của luồng, nên không có đảo ngược ưu tiên (priority inversion) kiểu kinh điển. Tuy nhiên nếu gói ưu tiên cao liên tục được gửi vào, gói ưu tiên thấp có thể bị trì hoãn vô hạn. Hiện chưa có cơ chế aging. Cách khắc phục nếu cần: cứ sau một khoảng thời gian chờ hoặc số lần bị vượt, tăng dần `priority` hiệu dụng của gói tin.

### Chi phí chặn (ngắt) và đánh thức

Khi điều kiện chưa thỏa và `timeout` khác 0, luồng không busy-wait mà bị đưa vào trạng thái ngủ. Chi phí chia theo bốn đường đi:

| Đường đi | Việc phải làm | Chi phí chính |
|---|---|---|
| **Nhanh (không chờ)** | Lấy mutex, kiểm tra điều kiện, thao tác, nhả mutex | Một lần lấy/nhả khóa. Không có context switch |
| **Non-blocking (`timeout=0.0`)** | Lấy mutex, thấy điều kiện chưa thỏa, nhả và trả `BLOCKED` | Cũng chỉ một lần lấy/nhả khóa. Phù hợp để GUI thăm dò mỗi tick mà không đóng băng |
| **Chặn (`WAIT`)** | Tạo khóa chờ, đưa vào danh sách chờ của Condition, nhả mutex, ngủ | Gọi hệ thống để ngủ và chuyển ngữ cảnh sang luồng khác (context switch) |
| **Đánh thức (`NOTIFY`)** | Chọn luồng chờ lâu nhất, mở khóa chờ của nó; luồng đó phải lấy lại mutex | Chuyển ngữ cảnh về luồng được đánh thức, tranh chấp mutex, tranh chấp GIL (CPython) |

Các khoản chi phí cụ thể của đường chặn và đánh thức:

1. **Chuyển ngữ cảnh hai chiều:** một lần khi luồng đi ngủ, một lần khi được đánh thức. Đây là khoản lớn nhất, lớn hơn nhiều so với đường nhanh. Con số cụ thể phụ thuộc hệ điều hành và máy, nên cần đo thực nghiệm (xem mục so sánh bên dưới).
2. **"Tỉnh dậy rồi lại bị chặn":** `NOTIFY` bắt buộc gọi khi đang giữ mutex (Python báo lỗi nếu gọi khi không giữ). Luồng được đánh thức có thể chạy trước khi luồng gọi `NOTIFY` kịp `UNLOCK`, nên nó lại bị chặn ở mutex trong chốc lát và tốn thêm một lần chuyển ngữ cảnh.
3. **Tranh chấp mutex và chen ngang (barging):** giữa lúc `NOTIFY` và lúc luồng được đánh thức lấy lại được mutex, một luồng khác vừa đến có thể chen vào lấy mất gói tin hoặc chỗ trống. Luồng vừa tỉnh thấy điều kiện sai, quay lại ngủ, mất công đánh thức vô ích. Đây là lý do cần vòng `WHILE`.
4. **Thức giả (spurious wakeup):** luồng có thể tỉnh dậy mà không có `notify` nào. Chi phí chỉ là một lần kiểm tra lại điều kiện, nhưng buộc phải xử lý bằng `WHILE`.
5. **Hết hạn (`timeout > 0`):** thêm chi phí đọc đồng hồ và tính thời gian còn lại ở mỗi vòng. Nên dùng `time.monotonic()` thay cho `time.time()` để không bị ảnh hưởng khi đồng hồ hệ thống bị chỉnh.

### Ảnh hưởng của cấu trúc dữ liệu lên độ trễ đánh thức

Gọi `n` là số gói tin đang có trong hàng đợi. Các lựa chọn cấu trúc dữ liệu:

| Cấu trúc | Chèn | Lấy phần tử đầu | Snapshot theo thứ tự ưu tiên | Ghi chú |
|---|---|---|---|---|
| Danh sách sắp xếp (đang dùng) | O(n) so sánh + O(n) dịch chuyển | O(n) với `pop(0)` | O(n), danh sách đã có sẵn thứ tự | Dễ cho GUI hiển thị đúng thứ tự |
| `heapq` | O(log n) | O(log n) | O(n log n), phải sắp xếp một bản sao | Nhanh hơn khi `n` lớn, nhưng khó hiển thị |
| `collections.deque` (chỉ FIFO) | O(1) | O(1) với `popleft()` | O(n) | Phù hợp chế độ FIFO |

Dung lượng hàng đợi trong đồ án nhỏ (hiển thị trên GUI) nên chênh lệch thực tế không đáng kể; danh sách sắp xếp được chọn vì `get_state()` cần thứ tự ưu tiên sẵn có.

Luồng được đánh thức phải chờ mutex được nhả. Thời gian giữ mutex càng dài thì độ trễ này càng lớn. Ở chế độ Priority, phép chèn O(n) và `pop(0)` O(n) nằm trong vùng găng, nên chi phí cấu trúc dữ liệu cộng thẳng vào độ trễ của các luồng khác. Với dung lượng nhỏ thì không đáng kể, nhưng khi tăng dung lượng thì `heapq` (chèn/lấy O(log n)) hoặc `deque` (FIFO) sẽ có lợi hơn.

### `notify()` hay `notify_all()`, và lý do dùng hai Condition

- Code dùng `notify()`: mỗi thao tác chỉ đánh thức tối đa một luồng, nên chi phí đánh thức là O(1) cho mỗi thao tác.
- `notify_all()` đánh thức mọi luồng đang chờ (k luồng) nhưng chỉ một luồng làm được việc, k − 1 luồng còn lại lại ngủ tiếp. Đây là hiện tượng thundering herd. `notify_all()` chỉ dùng trong `reset()` (hiếm gặp và cần thiết).
- Nếu chỉ dùng **một** Condition cho cả hai điều kiện thì `notify()` có thể đánh thức nhầm loại luồng (Producer đánh thức Producer khác) và gây mất tín hiệu, buộc phải chuyển sang `notify_all()`. Tách thành `not_full` và `not_empty` giúp mỗi tín hiệu đến đúng đối tượng.

### So sánh với Mutex + Semaphore

| Tiêu chí | Monitor (`message_queue.py`) | Mutex + 2 Semaphore (`shared_memory.py`) |
|---|---|---|
| Số lần lấy/nhả khóa cho mỗi thao tác | 1 mutex | `threading.Semaphore` của Python tự dùng một Condition bên trong, nên mỗi thao tác chạm tới khóa của semaphore thứ nhất, mutex, rồi khóa của semaphore thứ hai |
| Điều kiện chờ | Viết tùy ý trong `WHILE` | Cố định là đếm chỗ trống/gói tin |
| Đánh thức | Qua `Condition.notify` | Qua `Semaphore.release` |
| Xử lý thức giả, chen ngang | Tự xử lý bằng `WHILE` | Semaphore tự xử lý |

Theo đó phương án Monitor có xu hướng ít thao tác đồng bộ hơn cho mỗi gói tin. Đây là nhận định từ cách thư viện hiện thực, cần xác nhận bằng đo thực nghiệm.

---

## 3.2.8. Hạn chế đã biết và hướng cải tiến

1. Quy ước trạng thái khi hết `timeout > 0` (`TIMEOUT` ở Message Queue so với `BLOCKED` ở Shared Memory và docstring interface) cần được nhóm thống nhất.
2. Ở chế độ non-blocking (`timeout=0.0`), tiến trình bị chặn không được ghi vào `blocked_processes`, nên GUI không hiển thị được tiến trình đang bị chặn khi chạy từng bước.
3. `_normalize_packet` với đầu vào `dict` chưa chuyển `simulate_error` và `mechanism` vào gói tin.
4. Chưa có cơ chế aging chống đói gói tin ưu tiên thấp.
5. Dùng `time.monotonic()` thay cho `time.time()` trong tính thời gian chờ.
6. Ở chế độ FIFO có thể dùng `deque`; khi dung lượng lớn có thể cân nhắc `heapq` cho chế độ Priority.

---

*Tài liệu đặc tả kỹ thuật & thuật toán hợp nhất của phân hệ Message Queue (gộp từ các bản đặc tả HDH-14/HDH-22/HDH-27 và bản phân tích HDH-89).*
