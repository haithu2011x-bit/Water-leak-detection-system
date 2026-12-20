# Tài liệu dự án

Tài liệu trong thư mục này được chia thành tài liệu kỹ thuật đang áp dụng và tài liệu lưu trữ theo giai đoạn phát triển.

## 1. Vận hành và cấu hình hiện hành

| Tài liệu | Nội dung |
|---|---|
| [MODEL_CONFIG_20261124.md](MODEL_CONFIG_20261124.md) | Cấu hình thủy lực, GPIO, firmware, hệ số hiệu chuẩn và model |
| [QUY_TRINH_HIEU_CHUAN.md](QUY_TRINH_HIEU_CHUAN.md) | Quy trình CAL/CHECK cho ba cảm biến YF-S401 |
| [TEST_PLAN_REAL.md](TEST_PLAN_REAL.md) | Ma trận N0–N3, L1–L5, F1 và quy trình thu dữ liệu |
| [BANG_SO_SANH_THUC_NGHIEM.md](BANG_SO_SANH_THUC_NGHIEM.md) | Kết quả đánh giá holdout và định vị Zone |
| [USB_SERIAL_GUIDE.md](USB_SERIAL_GUIDE.md) | Kết nối ESP32 với laptop qua USB Serial |
| [MQTT_DATA_CONTRACT.md](MQTT_DATA_CONTRACT.md) | Cấu trúc telemetry MQTT v2 |
| [ALERT_EVENT_CONTRACT.md](ALERT_EVENT_CONTRACT.md) | Trường dữ liệu và vòng đời cảnh báo |
| [CHUAN_DU_LIEU_V2.md](CHUAN_DU_LIEU_V2.md) | Quy ước schema telemetry v2 |

## 2. Template và ví dụ

- `calibration_trials_template.csv`: mẫu ghi các lượt hiệu chuẩn.
- `mqtt_packet_example.json`: payload MQTT v2 mẫu.

## 3. Tài liệu lưu trữ

Các tài liệu thuộc giai đoạn chuẩn bị phần mềm/phần cứng và lập đề cương ban đầu được chuyển vào [archive/](archive/):

- `PHAN_MEM_TRUOC_PHAN_CUNG.md`
- `HARDWARE_ARRIVAL.md`
- `checklist_ngay_nhan_hang.md`
- `REPORT_OUTLINE.md`

Các file DOCX hiện có trong thư mục `Docs/` được giữ nguyên.
