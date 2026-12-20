# Project II — Hệ thống phát hiện rò rỉ nước

**Mã học phần:** IT3931 · HUST

## 1. Giới thiệu

Dự án xây dựng hệ thống IoT giám sát lưu lượng trên mô hình đường ống hai nhánh. Hệ thống thu thập số đo từ ESP32, lưu telemetry vào SQLite, hiển thị trên Streamlit và kết hợp Rule Baseline với Isolation Forest để phát hiện trạng thái nghi ngờ rò rỉ, ước lượng zone.

Kiến trúc dữ liệu:

```text
ESP32
  └── USB Serial (chính) / MQTT (tùy chọn)
        └── Collector
              └── SQLite (data/water.db)
                    ├── Streamlit Dashboard
                    └── Hybrid Detector
                          └── Alert Engine
```

## 2. Cấu trúc repository

| Thư mục | Nội dung |
|---|---|
| `ai/` | Trích xuất đặc trưng, huấn luyện và đánh giá Isolation Forest |
| `backend/` | Collector USB Serial/MQTT và tiện ích mô phỏng |
| `dashboard/` | Giao diện Streamlit và các trang vận hành |
| `firmware/water_node_usb/` | Firmware ESP32 dùng USB Serial |
| `tools/` | Hiệu chuẩn, phát hiện realtime, cảnh báo, kiểm tra và sao lưu |
| `data/calibration/` | CSV và báo cáo hiệu chuẩn |
| `data/real_sessions/` | Các phiên train, validation, holdout và kết quả đánh giá |
| `tests/` | Unit test và kiểm tra hợp đồng giao diện |
| `config/` | Mẫu cấu hình phê duyệt model và runtime arming |
| `Docs/` | Tài liệu kỹ thuật; xem [mục lục tài liệu](Docs/README.md) |

## 3. Phần cứng và firmware

Mô hình hiện tại gồm:

- 1 ESP32-WROOM-32D.
- 3 cảm biến lưu lượng YF-S401.
- 1 bơm DC 12 V dùng nguồn riêng.
- 2 van tạo rò; không sử dụng cảm biến áp suất.

| Kênh | Vị trí | GPIO | Hệ số BOTH (xung/L) |
|---|---|---:|---:|
| MAIN | Ống chính sau bơm, trước điểm chia nhánh | 25 | 5224.697 |
| Z1 | Nhánh trái, sau van rò | 26 | 5144.667 |
| Z2 | Nhánh phải, sau van rò | 27 | 4625.556 |

Firmware vận hành: `firmware/water_node_usb/water_node_usb.ino`.

- `CALIBRATION_MODE = false`.
- Debounce: `1500 µs`.
- USB Serial: `115200 baud`, chu kỳ gửi mẫu danh nghĩa 1 giây.
- Công thức lưu lượng: `(pulses / pulses_per_liter) × (60 / dt_seconds)`.

### Kết quả CHECK hiệu chuẩn

Hệ số được tính từ 3 lượt CAL theo đường nước BOTH; CHECK độc lập không dùng để fit hệ số.

| Sensor | Thể tích đo | Thể tích suy ra từ xung | Sai số CHECK |
|---|---:|---:|---:|
| MAIN | 2400.0 mL | 2450.5 mL | +2.10% |
| Z1 | 1100.0 mL | 1269.1 mL | +15.37% |
| Z2 | 1300.0 mL | 1399.4 mL | +7.65% |

Z1 và Z2 vượt mốc xem xét 5% của quy trình. Cần lưu ý sai số này khi diễn giải các kết quả định lượng. Chi tiết tại `data/calibration/ket_qua_hieu_chuan.txt`.

## 4. Dữ liệu thực nghiệm và phạm vi đánh giá

Dataset hiện có 10 phiên CSV độc lập:

- 1 phiên train.
- 1 phiên validation.
- 8 phiên holdout, gồm 565 cửa sổ.

Holdout hiện bao gồm các kịch bản N0, N1, N2 và L1–L5. **N3 và F1 chưa có trong tập holdout được báo cáo.** Ma trận kịch bản của dự án vẫn là N0–N3, L1–L5 và F1.

Model được ghi trong báo cáo: `real-v1-hybrid`; ngưỡng Isolation Forest là `0.574458`, ngưỡng residual của Rule là `0.1500 L/min`.

### Phát hiện theo từng cửa sổ (Window-level)

| Phương pháp | TP | TN | FP | FN | Precision | Recall | F1-score | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Baseline | 281 | 284 | 0 | 0 | 100.0% | 100.0% | 100.0% | 0.0% |
| Isolation Forest | 273 | 83 | 201 | 8 | 57.6% | 97.2% | 72.3% | 70.8% |
| Hybrid (IForest AND Rule) | 273 | 284 | 0 | 8 | 100.0% | 97.2% | 98.6% | 0.0% |

### Phát hiện realtime (`streak >= 3`)

| Phương pháp | TP | TN | FP | FN | Precision | Recall | F1-score | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Baseline | 271 | 284 | 0 | 10 | 100.0% | 96.4% | 98.2% | 0.0% |
| Isolation Forest | 255 | 126 | 158 | 26 | 61.7% | 90.8% | 73.5% | 55.6% |
| Hybrid (IForest AND Rule) | 255 | 284 | 0 | 26 | 100.0% | 90.8% | 95.2% | 0.0% |

Hybrid phát hiện sau 3 giây trên các phiên rò L1–L5 trong báo cáo hiện tại.

### Định vị Zone

| Cấu hình | Định vị đúng | Rơi về MAIN | Nhầm nhánh đối diện |
|---|---:|---:|---:|
| Margin = 0.15 | 74/281 (26.3%) | 207 | 0 |
| Margin = 0.03 | 216/281 (76.9%) | 65 | 0 |

Kết quả định vị là phân loại zone nghi ngờ từ lưu lượng, không phải vị trí rò chính xác theo mét. Các chỉ số trên chỉ phản ánh 8 phiên holdout hiện có.

Nguồn số liệu: `Docs/BANG_SO_SANH_THUC_NGHIEM.md` và `data/real_sessions/benchmark_holdout_report.json`.

## 5. Cài đặt và kiểm thử

Yêu cầu Python 3.13 theo workflow CI.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Chạy các kiểm tra giống CI:

```powershell
.\.venv\Scripts\python.exe -m compileall -q ai backend dashboard tools tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
.\.venv\Scripts\python.exe tools\flow_calibration.py check --input Docs\calibration_trials_template.csv
```

GitHub Actions chạy các bước này trên Ubuntu và Windows. Workflow: `.github/workflows/projectii-checks.yml`.

## 6. Chạy ứng dụng

### USB Serial (phương án chính)

Đóng Arduino Serial Monitor trước khi mở cổng COM bằng Collector.

```powershell
.\.venv\Scripts\python.exe tools\run_local.py --transport serial --serial-port COMx --port 8501
```

Thay `COMx` bằng cổng ESP32 trong Device Manager. Mở Dashboard tại `http://localhost:8501`. USB Serial không cần MQTT broker.

### MQTT (tùy chọn)

Khởi động Mosquitto và cấu hình kết nối trong môi trường chạy, sau đó:

```powershell
.\.venv\Scripts\python.exe tools\run_local.py --transport mqtt --port 8501
```

Dừng Collector và Dashboard bằng `Ctrl+C`.

## 7. Benchmark và phê duyệt model

Chạy benchmark:

```powershell
.\.venv\Scripts\python.exe tools\benchmark_holdout.py
```

Script cần hai artifact cục bộ: `ai/iforest.joblib` và `ai/iforest_meta.json`. Các file này không có trong repository hiện tại và bị loại khỏi Git; cần có đúng artifact tương ứng với báo cáo để tái lập nguyên trạng các chỉ số đã lưu. Chạy `ai/train_real.py` sẽ tạo model candidate mới, không đảm bảo tái tạo đúng artifact của báo cáo cũ.

Các file `config/model_approval.example.json` và `config/runtime_arming.example.json` là mẫu cấu hình. Tệp phê duyệt và arming thực tế do người vận hành tạo sau khi kiểm tra dữ liệu, model và thiết bị; không đưa các tệp runtime này lên Git.

## 8. Tài liệu

Xem [Docs/README.md](Docs/README.md) để mở tài liệu phần cứng, hiệu chuẩn, giao thức dữ liệu, kế hoạch thực nghiệm và kết quả holdout.
