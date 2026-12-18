# Cấu hình mô hình thực tế — Project II (cập nhật 18/12/2026)

## 1. Cấu hình thủy lực và ánh xạ cảm biến

Mô hình cố định gồm 1 ESP32-WROOM-32D, 3 cảm biến lưu lượng YF-S401, 1 bơm DC 12 V dùng nguồn cách ly và 2 van tạo rò. Không sử dụng cảm biến áp suất.

| Sensor | Vị trí lắp đặt | GPIO | Trường dữ liệu |
|---|---|---:|---|
| S0 | Ống chính sau bơm, trước chữ T chia nhánh | 25 | `flow_main` |
| S1 | Nhánh trái Zone 1, sau van rò trái | 26 | `flow_z1` |
| S2 | Nhánh phải Zone 2, sau van rò phải | 27 | `flow_z2` |

Nhìn theo chiều dòng nước: Bồn → Bơm → S0 → T chia nhánh. Mỗi nhánh có van tạo rò trước cảm biến nhánh tương ứng; sau cảm biến là đường hồi. Đóng van rò không đồng nghĩa ngừng tuần hoàn qua nhánh.

## 2. Firmware USB đang chốt

Tệp firmware vận hành: `firmware/water_node_usb/water_node_usb.ino`.

- `CALIBRATION_MODE = false`.
- `PULSES_PER_LITER_MAIN = 5224.697f`.
- `PULSES_PER_LITER_Z1 = 5144.667f`.
- `PULSES_PER_LITER_Z2 = 4625.556f`.
- Lọc chống dội xung: `MIN_PULSE_INTERVAL_US = 1500`.
- USB Serial: 115200 baud; chu kỳ gửi mẫu danh nghĩa 1 giây.
- Payload có `device_id`, `boot_id`, `seq`, `ts_ms`, `flow_main`, `flow_z1`, `flow_z2`; không có trường áp suất.

Các hệ số trên được tính từ ba lượt CAL theo `flow_path = BOTH` cho từng cảm biến; lượt CHECK độc lập không dùng để fit hệ số. Chi tiết phép đo nằm tại `data/calibration/calibration_trials.csv` và `data/calibration/ket_qua_hieu_chuan.txt`.

**Lưu ý kết quả CHECK:** sai số ghi nhận là MAIN +2.10%, Z1 +15.37% và Z2 +7.65%. Báo cáo hiệu chuẩn đánh dấu Z1 và Z2 vượt mốc xem xét 5%; đây là cảnh báo cần lưu ý khi diễn giải độ chính xác, không phải tiêu chuẩn chứng nhận cảm biến.

## 3. Quy trình và ma trận thực nghiệm

Ma trận kịch bản chuẩn: `N0–N3`, `L1–L5`, `F1`. Không dùng kịch bản N4.

- N0–N3: các trạng thái bình thường, gồm bơm tắt, tuần hoàn ổn định, bật/tắt bơm và tuần hoàn kéo dài.
- L1/L3: rò Zone 1; L2/L4: rò Zone 2; L5: rò đồng thời hai nhánh.
- F1: lỗi cảm biến hoặc ngắt tín hiệu.

Bộ dữ liệu REAL được lưu theo phiên độc lập: 10 CSV gồm 1 phiên train, 1 phiên validation và 8 phiên holdout. Báo cáo holdout dùng 565 cửa sổ từ 8 phiên độc lập. Không chỉnh sửa hoặc gộp các CSV gốc khi chỉ cập nhật tài liệu.

## 4. Phát hiện Hybrid và định vị Zone

Bộ realtime ở `tools/realtime_detection.py` kết hợp Isolation Forest với cổng cân bằng lưu lượng (Hybrid: IForest AND balance-residual gate). Chỉ duy trì cảnh báo khi đạt chuỗi `streak >= 3`; ngưỡng so sánh định vị Zone trong mã hiện tại là `margin = 0.03`.

Residual được tính bằng `flow_main - flow_z1 - flow_z2`. Kết quả Zone chỉ là vùng nghi ngờ theo số đo lưu lượng, không phải tọa độ hoặc vị trí chính xác theo mét. Cần đối chiếu tình trạng đường ống và kiểm tra thực địa.

## 5. Tài liệu liên quan

- `Docs/QUY_TRINH_HIEU_CHUAN.md`: quy trình đo và hiệu chuẩn.
- `Docs/TEST_PLAN_REAL.md`: ma trận kịch bản và giới hạn nhận dạng.
- `Docs/BANG_SO_SANH_THUC_NGHIEM.md`: bảng chỉ số holdout và định vị Zone.
- `data/real_sessions/benchmark_holdout_report.json`: kết quả benchmark dạng máy đọc được.
