"""Kiểm thử nạp CSV, điều khiển và xuất trace trên Qt offscreen."""

import csv
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"

try:
    from PyQt6.QtCore import QElapsedTimer, QEvent, QThreadPool, QTimer, Qt
    from PyQt6.QtGui import QFont, QFontDatabase, QMouseEvent
    from PyQt6.QtTest import QSignalSpy, QTest
    from PyQt6.QtWidgets import QApplication
    from src.gui.main_window import MainWindow, UIState
    HAS_PYQT6 = True
except ImportError:
    HAS_PYQT6 = False

from src.utils.csv_parser import CSVParser


SAMPLE = Path(__file__).resolve().parents[1] / "data/input/sample_messages.csv"
SAMPLE_COUNT = len(CSVParser().parse(SAMPLE))


@unittest.skipUnless(HAS_PYQT6, "PyQt6 is required for GUI tests")
class TestMainWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        # Qt offscreen trên Windows có thể không tự tìm được font hệ thống.
        if not QFontDatabase.families():
            fonts = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
            for filename in ("segoeui.ttf", "segoeuib.ttf", "seguisym.ttf"):
                path = fonts / filename
                if path.is_file():
                    QFontDatabase.addApplicationFont(str(path))
        cls.app.setFont(QFont("Segoe UI", 10))

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.window = MainWindow()
        self.window.controller.animation_ms = 0

    def tearDown(self):
        QThreadPool.globalInstance().waitForDone(5000)
        self.app.processEvents()
        self.window.close()
        self.window.deleteLater()
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def wait_for_validation(self):
        timer = QElapsedTimer()
        timer.start()
        while self.window.state == UIState.LOADING and timer.elapsed() < 5000:
            QTest.qWait(10)
        self.assertNotEqual(self.window.state, UIState.LOADING, "CSV load timed out")

    def load_sample(self):
        self.window.select_csv(SAMPLE)
        QTest.mouseClick(self.window.check_button, Qt.MouseButton.LeftButton)
        self.wait_for_validation()
        self.assertEqual(self.window.state, UIState.READY)

    def test_start_requires_successful_validation(self):
        self.assertFalse(self.window.start_button.isEnabled())
        self.assertFalse(self.window.pause_button.isEnabled())
        self.assertFalse(self.window.reset_button.isEnabled())
        self.window.select_csv(SAMPLE)
        self.assertFalse(self.window.start_button.isEnabled())
        self.assertTrue(self.window.check_button.isEnabled())
        self.window.validate_csv()
        self.wait_for_validation()
        self.assertTrue(self.window.start_button.isEnabled())
        self.assertEqual(self.window.row_count_label.text(), str(SAMPLE_COUNT))
        self.assertEqual(self.window.messages[0]["id"], 1)
        self.assertEqual(self.window.trace_table.rowCount(), 0)

    def test_error_then_valid_file(self):
        for contents, detail in (
            ("", "rỗng"),
            ("id,action\n1,PRODUCE\n", "thiếu cột"),
            ("id,action,sender,receiver\nabc,SEND,P1,C1\n", "số nguyên"),
            ("id,action,sender,receiver\n1,UNKNOWN,P1,C1\n", "action"),
            ("id,action,sender,receiver,priority\n1,SEND,P1,C1,99\n", "priority"),
            ("id,action,sender,receiver,simulate_error\n1,SEND,P1,C1,CHEKSUM\n", "simulate_error"),
            ("id,action,sender,receiver,delay_ms\n1,SEND,P1,C1,2147483648\n", "delay_ms"),
        ):
            with self.subTest(detail=detail):
                path = self.directory / "bad.csv"
                path.write_text(contents, encoding="utf-8")
                self.window.select_csv(path)
                self.window.validate_csv()
                self.wait_for_validation()
                self.assertIn("INVALID_DATA", self.window.file_feedback.text())
                self.assertIn(detail, self.window.file_feedback.text())
                self.assertFalse(self.window.start_button.isEnabled())
                self.assertEqual(self.window.messages, [])
                self.assertTrue(self.window.browse_button.isEnabled())
        self.load_sample()

    def test_removed_file_does_not_leave_old_data_ready(self):
        self.load_sample()
        self.window.select_csv(self.directory / "missing.csv")
        self.window.validate_csv()
        self.wait_for_validation()
        self.assertIn("FILE_READ_ERROR", self.window.file_feedback.text())
        self.assertFalse(self.window.start_button.isEnabled())
        self.assertEqual(self.window.messages, [])
        self.assertEqual(self.window.total_steps_label.text(), "0")

    def test_malformed_csv_and_invalid_encoding_are_reported(self):
        for content, code in (
            (b'id,action,sender,receiver\n1,SEND,P1,"C1\n', "INVALID_CSV"),
            (b"\xff\xfe\xff", "FILE_READ_ERROR"),
        ):
            with self.subTest(code=code):
                path = self.directory / "bad.csv"
                path.write_bytes(content)
                self.window.select_csv(path)
                self.window.validate_csv()
                self.wait_for_validation()
                self.assertIn(code, self.window.file_feedback.text())
                self.assertFalse(self.window.start_button.isEnabled())
                self.assertEqual(self.window.messages, [])

    def test_start_pause_resume_reset_signals_and_configuration(self):
        self.load_sample()
        self.window.mechanism_combo.setCurrentIndex(2)
        self.window.buffer_spin.setValue(8)
        self.window.producer_spin.setValue(3)
        self.window.consumer_spin.setValue(2)
        start = QSignalSpy(self.window.start_requested)
        pause = QSignalSpy(self.window.pause_requested)
        resume = QSignalSpy(self.window.resume_requested)
        reset = QSignalSpy(self.window.reset_requested)
        QTest.mouseClick(self.window.start_button, Qt.MouseButton.LeftButton)
        self.assertEqual(len(start), 1)
        self.assertEqual(len(start[0][0]), SAMPLE_COUNT)
        self.assertEqual(start[0][1], {
            "mechanism": "MESSAGE_QUEUE", "buffer_capacity": 8,
            "producer_count": 3, "consumer_count": 2,
            "is_priority": False,
        })
        self.assertFalse(self.window.browse_button.isEnabled())
        self.assertFalse(self.window.buffer_spin.isEnabled())
        QTest.mouseClick(self.window.pause_button, Qt.MouseButton.LeftButton)
        self.assertEqual(len(pause), 1)
        self.assertEqual(self.window.state, UIState.PAUSED)
        QTest.mouseClick(self.window.start_button, Qt.MouseButton.LeftButton)
        self.assertEqual(len(resume), 1)
        self.assertEqual(len(start), 1)
        QTest.mouseClick(self.window.reset_button, Qt.MouseButton.LeftButton)
        self.assertEqual(len(reset), 1)
        self.assertEqual(self.window.state, UIState.READY)
        self.assertEqual(len(self.window.messages), SAMPLE_COUNT)
        self.assertTrue(self.window.buffer_spin.isEnabled())

    def test_priority_queue_checkbox_toggle_and_config(self):
        self.load_sample()
        # Default is SHARED_MEMORY: checkbox should be disabled and unchecked
        self.assertFalse(self.window.priority_checkbox.isEnabled())
        self.assertFalse(self.window.priority_checkbox.isChecked())

        # Switch to MESSAGE_QUEUE: checkbox should become enabled
        self.window.mechanism_combo.setCurrentIndex(2)
        self.assertTrue(self.window.priority_checkbox.isEnabled())

        # Check the box
        self.window.priority_checkbox.setChecked(True)
        self.assertTrue(self.window.configuration()["is_priority"])

        # Switch back to SHARED_MEMORY: checkbox should be disabled and unchecked
        self.window.mechanism_combo.setCurrentIndex(0)
        self.assertFalse(self.window.priority_checkbox.isEnabled())
        self.assertFalse(self.window.priority_checkbox.isChecked())
        self.assertFalse(self.window.configuration()["is_priority"])

    def test_validation_runs_without_blocking_ui(self):
        release = threading.Event()
        parse = CSVParser().parse

        def slow_parse(path):
            release.wait(3)
            return parse(path)

        with patch("src.gui.main_window.CSVParser.parse", side_effect=slow_parse):
            try:
                self.window.select_csv(SAMPLE)
                self.window.validate_csv()
                self.assertEqual(self.window.state, UIState.LOADING)
                self.assertFalse(self.window.browse_button.isEnabled())
                self.assertFalse(self.window.check_button.isEnabled())
                ticks = []
                QTimer.singleShot(0, lambda: ticks.append(True))
                QTest.qWait(20)
                self.assertTrue(ticks, "UI event loop did not process the timer")
                self.window.select_csv(self.directory / "other.csv")
                self.assertEqual(self.window.selected_path, SAMPLE)
            finally:
                release.set()
                self.wait_for_validation()

    def test_cancel_file_dialog_keeps_valid_selection(self):
        self.load_sample()
        with patch("src.gui.main_window.QFileDialog.getOpenFileName", return_value=("", "")):
            QTest.mouseClick(self.window.browse_button, Qt.MouseButton.LeftButton)
        self.assertEqual(self.window.selected_path, SAMPLE)
        self.assertEqual(self.window.state, UIState.READY)

    def test_export_trace_preserves_csv_content_and_reset_clears_it(self):
        self.load_sample()
        self.assertFalse(self.window.export_button.isEnabled())
        trace = [1, "2026-10-18 10:00:00", 1, "P1", "SEND", "SHARED_MEMORY",
                 "SUCCESS", 12, 'Gửi tin nhắn, "xin chào"\nDòng hai']
        self.window.append_trace(trace)
        self.assertTrue(self.window.export_button.isEnabled())
        path = self.directory / "trace.csv"
        self.assertTrue(self.window.export_trace(path))
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(rows[0], list(self.window.TRACE_COLUMNS))
        self.assertEqual(rows[1], [str(value) for value in trace])
        self.window._start()
        self.window._reset()
        self.assertEqual(self.window.trace_table.rowCount(), 0)
        self.assertFalse(self.window.export_button.isEnabled())

    def test_export_failure_is_reported_without_exception(self):
        self.assertFalse(self.window.export_trace(self.directory / "missing" / "trace.csv"))
        self.assertIn("Không thể xuất trace", self.window.statusBar().currentMessage())

    def test_trace_status_colors_and_export_preserve_content(self):
        expected = [("SUCCESS", "#dcfce7"), ("BLOCKED", "#fef3c7"),
                    ("TIMEOUT", "#ffedd5"), ("ERROR", "#fee2e2"),
                    ("CUSTOM", "#f1f5f9")]
        rows = []
        for row, (status, background) in enumerate(expected):
            values = [row + 1, "10:00:00", 1, "P1", "SEND", "SHARED_MEMORY",
                      status, "0.100", 'Nội dung, "Unicode"\nDòng hai']
            rows.append([str(value) for value in values])
            self.window.append_trace(values)
            for column, value in enumerate(values):
                item = self.window.trace_table.item(row, column)
                self.assertEqual(item.background().color().name(), background)
                self.assertEqual(item.text(), str(value))
                self.assertEqual(item.toolTip(), str(value))
        path = self.directory / "statuses.csv"
        self.assertTrue(self.window.export_trace(path))
        with path.open(encoding="utf-8-sig", newline="") as stream:
            self.assertEqual(list(csv.reader(stream)), [list(self.window.TRACE_COLUMNS)] + rows)

    def test_writing_frame_then_snapshot_clears_transient_state(self):
        widget = self.window.buffer_slots
        widget.set_frame({"phase": "WRITING", "slot_index": 0,
                          "snapshot": {"capacity": 2, "buffer": [None, None]}})
        self.assertEqual(widget.slot_state(0), "WRITING")
        self.assertEqual(widget.slot_state(1), "EMPTY")
        widget.set_snapshot({"capacity": 2, "buffer": [{"id": 1}, None]})
        self.assertEqual(widget.slot_state(0), "WRITTEN")
        self.assertIsNone(widget.phase)

    def test_hover_after_buffer_shrinks_before_repaint_is_safe(self):
        widget = self.window.buffer_slots
        widget.resize(400, 108)
        for name, update in (
            ("capacity", lambda: widget.set_capacity(2)),
            ("snapshot", lambda: widget.set_snapshot({"capacity": 2, "buffer": [None, None]})),
        ):
            with self.subTest(update=name):
                buffer = [None] * 1024
                buffer[1023] = {"id": 1, "message": "Hello"}
                widget.set_frame({"phase": "READING", "slot_index": 1023,
                                  "snapshot": {"capacity": 1024, "buffer": buffer}})
                self.assertFalse(widget.grab().isNull())
                position = widget._hit_boxes[-1][0].center()
                event = QMouseEvent(QEvent.Type.MouseMove, position, position,
                                    Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
                                    Qt.KeyboardModifier.NoModifier)
                widget.mouseMoveEvent(event)
                self.assertIn("Ô 1023", widget.toolTip())
                update()
                widget.mouseMoveEvent(event)
                self.assertEqual(widget.toolTip(), "")
                self.assertFalse(widget.grab().isNull())

    def test_trace_follows_tail_without_interrupting_history_reading(self):
        self.window.show()
        self.app.processEvents()
        values = [1, "10:00:00", 1, "P1", "SEND", "SHARED_MEMORY", "SUCCESS", 0, "OK"]
        for _ in range(60):
            self.window.append_trace(values)
        self.app.processEvents()
        scrollbar = self.window.trace_table.verticalScrollBar()
        self.assertGreater(scrollbar.maximum(), 0)
        self.assertEqual(scrollbar.value(), scrollbar.maximum())
        scrollbar.setValue(0)
        self.window.append_trace(values)
        self.app.processEvents()
        self.assertEqual(scrollbar.value(), 0)

    def test_capacity_updates_visualization(self):
        self.window.buffer_spin.setValue(1024)
        self.assertEqual(self.window.buffer_slots.capacity, 1024)
        self.assertEqual(self.window.buffer_count_label.text(), "Đang chứa: 0 / 1024")
        # Vẽ thực sự để kiểm tra widget ở dung lượng lớn vẫn hoạt động.
        self.window.show()
        self.app.processEvents()
        self.assertFalse(self.window.grab().isNull())

    def test_configuration_change_clears_completed_run_consistently(self):
        for setting in ("capacity", "mechanism", "priority"):
            with self.subTest(setting=setting):
                self.load_sample()
                self.window.mechanism_combo.setCurrentIndex(2)
                self.window._start()
                self.wait_for_simulation()
                self.assertGreater(self.window.trace_table.rowCount(), 0)
                if setting == "capacity":
                    self.window.buffer_spin.setValue(6)
                elif setting == "mechanism":
                    self.window.mechanism_combo.setCurrentIndex(0)
                else:
                    self.window.priority_checkbox.setChecked(True)
                self.assertIsNone(self.window.controller.core)
                self.assertEqual(self.window.trace_table.rowCount(), 0)
                self.assertEqual(self.window.processed_steps_label.text(), "0")
                self.assertEqual(self.window.buffer_chart.samples, [])
                self.assertTrue(all(item is None for item in self.window.buffer_slots.buffer))
                self.assertFalse(self.window.export_button.isEnabled())
                self.assertEqual(self.window.state, UIState.READY)
                self.assertEqual(len(self.window.messages), SAMPLE_COUNT)
                self.window._start()
                self.wait_for_simulation()
                self.assertEqual(self.window.trace_table.rowCount(), SAMPLE_COUNT)

    def test_default_layout_shows_all_panels_without_scrolling(self):
        self.window.show()
        self.app.processEvents()
        scroll = self.window.tabs.widget(0)
        self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(scroll.verticalScrollBar().maximum(), 0)
        self.assertTrue(self.window.export_button.isVisible())

    def wait_for_simulation(self):
        timer = QElapsedTimer()
        timer.start()
        while self.window.controller.running and timer.elapsed() < 3000:
            QTest.qWait(5)
        self.assertFalse(self.window.controller.running, "Simulation timed out")

    def test_csv_runs_core_updates_slots_stats_and_exports_trace(self):
        self.window.show()
        path = self.directory / "slots.csv"
        path.write_text(
            "id,action,sender,receiver,message,delay_ms,priority\n"
            "1,PRODUCE,P1,C1,Hello,0,0\n"
            "2,PRODUCE,P1,C1,World,0,0\n"
            "3,CONSUME,C1,P1,,0,0\n", encoding="utf-8",
        )
        self.window.select_csv(path)
        self.window.validate_csv()
        self.wait_for_validation()
        self.window.buffer_spin.setValue(2)
        self.window._start()
        self.wait_for_simulation()
        self.assertEqual(self.window.buffer_slots.buffer[1]["message"], "World")
        self.assertIsNone(self.window.buffer_slots.buffer[0])
        self.assertEqual(self.window.buffer_slots.slot_state(1), "WRITTEN")
        self.assertEqual(self.window.buffer_percent_label.text(), "50%")
        self.assertEqual(self.window.processed_steps_label.text(), "3")
        self.assertEqual(self.window._produced, 2)
        self.assertEqual(self.window._consumed, 1)
        self.assertEqual(len(self.window.buffer_chart.samples), 4)
        self.assertEqual(self.window.trace_table.rowCount(), 3)
        self.app.processEvents()
        self.assertEqual(self.window.tabs.widget(0).verticalScrollBar().maximum(), 0)
        exported = self.directory / "result.csv"
        self.assertTrue(self.window.export_trace(exported))
        with exported.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[-1][4], "CONSUME")
        self.assertIn("buffer=", rows[-1][-1])
        self.assertIn("Empty=1", rows[-1][-1])
        self.window._reset()
        self.assertEqual(self.window.buffer_slots.buffer, [None, None])
        self.assertEqual(self.window.buffer_chart.samples, [])
        self.assertEqual(self.window.processed_steps_label.text(), "0")
        self.assertEqual(len(self.window.messages), 3)

    def test_checksum_fault_does_not_deliver_packet_and_exports_error(self):
        path = self.directory / "checksum.csv"
        path.write_text(
            "id,action,sender,receiver,message,simulate_error\n"
            "1,PRODUCE,P1,C1,Corrupted,CHECKSUM\n"
            "2,PRODUCE,P1,C1,Valid,NONE\n"
            "3,CONSUME,C1,P1,,NONE\n"
            "4,CONSUME,C1,P1,,NONE\n",
            encoding="utf-8",
        )
        self.window.select_csv(path)
        self.window.validate_csv()
        self.wait_for_validation()
        for mechanism in ("SHARED_MEMORY", "MESSAGE_QUEUE"):
            with self.subTest(mechanism=mechanism):
                combo = self.window.mechanism_combo
                combo.setCurrentIndex(combo.findData(mechanism))
                self.window._start()
                self.wait_for_simulation()
                exported = self.directory / f"{mechanism}.csv"
                self.assertTrue(self.window.export_trace(exported))
                with exported.open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                self.assertEqual(
                    [row["Status"] for row in rows],
                    ["ERROR", "SUCCESS", "SUCCESS", "BLOCKED"],
                )
                self.assertIn("ERR_CHECKSUM_FAILED", rows[0]["Detail"])

    def test_reset_while_locked_clears_transient_display_and_timer(self):
        self.load_sample()
        self.window.controller.animation_ms = 60
        self.window.messages = [dict(self.window.messages[0], delay_ms=0)]
        self.window._start()
        timer = QElapsedTimer()
        timer.start()
        while self.window.buffer_slots.phase is None and timer.elapsed() < 1000:
            QTest.qWait(5)
        self.assertEqual(self.window.buffer_slots.phase, "LOCKED")
        self.assertIn("Khóa bởi", self.window.sync_state_label.text())
        self.window._pause()
        QTest.qWait(100)
        self.assertEqual(self.window.buffer_slots.phase, "LOCKED")
        self.window._reset()
        QTest.qWait(150)
        self.assertIsNone(self.window.buffer_slots.phase)
        self.assertEqual(self.window.buffer_slots.buffer, [None] * 5)
        self.assertEqual(self.window.trace_table.rowCount(), 0)
        self.assertFalse(self.window.controller.timer.isActive())

    def test_large_buffer_follows_active_slot_and_allows_paging(self):
        widget = self.window.buffer_slots
        widget.resize(400, 108)
        buffer = [None] * 1024
        buffer[1023] = {"id": 42, "message": "<message>"}
        widget.set_frame({"phase": "READING", "slot_index": 1023,
                          "snapshot": {"capacity": 1024, "buffer": buffer}})
        self.assertLessEqual(widget.first_visible, 1023)
        self.assertGreater(widget.first_visible + widget.visible_count(), 1023)
        self.assertEqual(widget.slot_state(1023), "READING")
        self.assertFalse(widget.grab().isNull())
        QTest.keyClick(widget, Qt.Key.Key_Left)
        self.assertLess(widget.first_visible + widget.visible_count(), 1024)
        widget.set_snapshot({"capacity": 1024, "buffer": buffer})
        self.assertEqual(widget.slot_state(1023), "WRITTEN")

    def test_failed_core_call_is_reported_in_gui_and_trace(self):
        self.load_sample()
        with patch("src.gui.simulation_controller.SharedMemory.produce", side_effect=RuntimeError("IPC error")):
            self.window._start()
            self.wait_for_simulation()
        self.assertEqual(self.window.state, UIState.READY)
        self.assertIn("IPC error", self.window.statusBar().currentMessage())
        self.assertEqual(self.window.trace_table.item(0, 6).text(), "ERROR")
        self.assertEqual(self.window.failed_steps_label.text(), "1")


if __name__ == "__main__":
    unittest.main()
