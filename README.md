# Project II — Hệ thống phát hiện rò rỉ nước (IT3931 · HUST)

## 1. Giới thiệu

Đồ án xây dựng hệ thống giám sát lưu lượng cho mô hình đường ống hai nhánh, phát hiện trạng thái nghi ngờ rò rỉ và hỗ trợ định vị Zone 1/Zone 2 bằng ba cảm biến lưu lượng. Cấu hình phần cứng được chốt gồm 1 ESP32-WROOM-32D, 3 cảm biến YF-S401, 1 bơm DC 12 V cách ly và 2 van tạo rò. **Không sử dụng cảm biến áp suất.**

## 2. Kiến trúc

```text
ESP32
  └─ USB Serial hoặc MQTT
       └─ Collector
            └─ SQLite (data/water.db)
                 ├─ Streamlit Dashboard
                 └─ Realtime Hybrid Detector
                      └─ Alert Engine + Zone Localization
```

Dashboard đọc dữ liệu từ SQLite để hiển thị và quản lý phiên. Bộ phát hiện realtime cũng đọc telemetry từ SQLite; hai thành phần không làm thay đổi dữ liệu cảm biến gốc. Chương trình khởi chạy local không tự tạo telemetry giả, huấn luyện mô hình hoặc tự kích hoạt cảnh báo AI.

## 3. Cấu hình phần cứng chuẩn

| Kênh | Cảm biến / vị trí | GPIO ESP32 | Hệ số hiệu chuẩn BOTH |
|---|---|---:|---:|
| S0 — `flow_main` | YF-S401, ống chính sau bơm và trước chữ T | GPIO25 | `5224.697f` |
| S1 — `flow_z1` | YF-S401, nhánh trái Zone 1, sau van rò trái | GPIO26 | `5144.667f` |
| S2 — `flow_z2` | YF-S401, nhánh phải Zone 2, sau van rò phải | GPIO27 | `4625.556f` |

Firmware `firmware/water_node_usb/water_node_usb.ino` đang dùng `CALIBRATION_MODE = false`, lọc chống dội xung `1500 µs` và USB Serial 115200 baud. Hệ số được tính từ dữ liệu hiệu chuẩn `BOTH`; chi tiết phép đo và sai số CHECK xem `data/calibration/ket_qua_hieu_chuan.txt`.

## 4. Dữ liệu REAL và kết quả Holdout

Bộ dữ liệu gồm **10 phiên CSV độc lập**: 1 train, 1 validation và 8 holdout. Báo cáo holdout hiện có **565 cửa sổ từ 8 phiên**. Ma trận kịch bản của hệ thống là `N0–N3`, `L1–L5`, `F1`; không dùng N4.

### Phát hiện theo từng cửa sổ (Window-level)

| Phương pháp | Precision | Recall | F1-score | FPR |
|---|---:|---:|---:|---:|
| Rule Baseline | 100.0% | 100.0% | **100.0%** | 0.0% |
| Isolation Forest thuần | 57.6% | 97.2% | **72.3%** | 70.8% |
| Hybrid (IForest ∧ Rule) | 100.0% | 97.2% | **98.6%** | 0.0% |

### Phát hiện Realtime (`streak >= 3`)

| Phương pháp | Precision | Recall | F1-score | FPR |
|---|---:|---:|---:|---:|
| Rule Baseline | 100.0% | 96.4% | **98.2%** | 0.0% |
| Isolation Forest thuần | 61.7% | 90.8% | **73.5%** | 55.6% |
| Hybrid (IForest ∧ Rule) | 100.0% | 90.8% | **95.2%** | 0.0% |

Hybrid có thời gian phát hiện 3 giây trên cả 5 kịch bản rò L1–L5 trong báo cáo holdout.

### Định vị Zone

Với 5 phiên rò L1–L5, thay đổi `margin` từ 0.15 xuống 0.03 làm tỷ lệ định vị đúng Zone tăng từ **74/281 (26.3%)** lên **216/281 (76.9%)**. Kết quả đạt 100% trên L3, L4, L5 và không có trường hợp nhầm sang nhánh đối diện; các trường hợp chưa đủ phân biệt được rơi an toàn về `main`.

Số liệu được trích từ `Docs/BANG_SO_SANH_THUC_NGHIEM.md` và `data/real_sessions/benchmark_holdout_report.json`. Chỉ số trên mô tả tập holdout đã lưu, không thay thế kiểm chứng thực địa hoặc bảo đảm hiệu năng trong mọi điều kiện.

## 5. Cài đặt môi trường (Windows)

Yêu cầu Python 3.13 theo workflow CI:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 6. Kiểm tra mã nguồn và unit test

```powershell
.\.venv\Scripts\python.exe -m compileall -q ai backend dashboard tools tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

Workflow `.github/workflows/projectii-checks.yml` chạy compileall, toàn bộ unittest và kiểm tra template hiệu chuẩn trên Ubuntu và Windows với Python 3.13.

## 7. Chạy demo local qua USB Serial

Đóng Arduino Serial Monitor trước khi khởi động Collector để tránh hai tiến trình cùng chiếm cổng COM. Thay `COMx` bằng cổng thực tế của ESP32:

```powershell
.\.venv\Scripts\python.exe tools\run_local.py --transport serial --serial-port COMx
```

Mở Dashboard tại `http://localhost:8501`. Khi dùng USB Serial, không cần MQTT broker. Có thể dùng MQTT thay thế bằng:

```powershell
.\.venv\Scripts\python.exe tools\run_local.py --transport mqtt
```

Với MQTT, cần khởi động Mosquitto trước và cấu hình Collector theo môi trường mạng của bạn. Dừng chương trình bằng Ctrl+C.

## 8. Chạy lại benchmark Holdout

```powershell
.\.venv\Scripts\python.exe tools\benchmark_holdout.py
```

Công cụ đọc các CSV trong `data/real_sessions/holdout/`, cùng hai artifact mô hình cục bộ `ai/iforest.joblib` và `ai/iforest_meta.json`. Hai artifact này không được commit lên Git; cần có đúng bộ model/metadata dùng cho báo cáo trước khi chạy. Benchmark ghi kết quả vào `data/real_sessions/benchmark_holdout_report.json` và `Docs/BANG_SO_SANH_THUC_NGHIEM.md`.

## 9. Phê duyệt mô hình và kích hoạt realtime

`config/model_approval.json` và `config/runtime_arming.json` là các tệp runtime cục bộ, được `.gitignore` chặn và **không được commit**. Chỉ người vận hành mới tạo/cấp phê duyệt sau khi kiểm tra nguồn gốc model, SHA256, dữ liệu REAL và điều kiện phần cứng. Runtime arming hết hạn sau tối đa 24 giờ và cần được xác nhận lại cho phiên vận hành tiếp theo. Không tạo hai tệp này chỉ để làm cho kiểm thử hoặc demo hiển thị trạng thái sẵn sàng.

## 10. Tài liệu chính

- `Docs/QUY_TRINH_HIEU_CHUAN.md`: quy trình hiệu chuẩn ba cảm biến.
- `Docs/TEST_PLAN_REAL.md`: ma trận N0–N3, L1–L5, F1 và quy trình thực nghiệm.
- `Docs/MODEL_CONFIG_20261124.md`: cấu hình phần cứng, firmware và mô hình đã chốt.
- `Docs/BANG_SO_SANH_THUC_NGHIEM.md`: kết quả định lượng trên holdout độc lập.
