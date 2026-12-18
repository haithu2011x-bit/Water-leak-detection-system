# Bảng So Sánh Định Lượng Trên Tập Holdout Độc Lập

- **Model version:** `real-v1-hybrid` | **IForest threshold:** `0.574458` | **Rule residual threshold:** `+0.1500 L/min`
- **Tổng số cửa sổ holdout:** `565` (từ `8` phiên độc lập)

## 1. So sánh phát hiện rò rỉ (mức từng cửa sổ - Window-level)

| Phương pháp | TP | TN | FP | FN | Precision | Recall | F1-score | FPR |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Rule Baseline (cân bằng lưu lượng) | 281 | 284 | 0 | 0 | 100.0% | 100.0% | **100.0%** | 0.0% |
| Isolation Forest thuần | 273 | 83 | 201 | 8 | 57.6% | 97.2% | **72.3%** | 70.8% |
| Hybrid (IForest ∧ Rule) | 273 | 284 | 0 | 8 | 100.0% | 97.2% | **98.6%** | 0.0% |

## 2. So sánh ở chế độ vận hành Realtime (`streak >= 3` giây liên tiếp)

| Phương pháp | TP | TN | FP | FN | Precision | Recall | F1-score | FPR |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Rule Baseline (cân bằng lưu lượng) | 271 | 284 | 0 | 10 | 100.0% | 96.4% | **98.2%** | 0.0% |
| Isolation Forest thuần | 255 | 126 | 158 | 26 | 61.7% | 90.8% | **73.5%** | 55.6% |
| Hybrid (IForest ∧ Rule) | 255 | 284 | 0 | 26 | 100.0% | 90.8% | **95.2%** | 0.0% |

## 3. Chi tiết theo từng phiên Holdout & Định vị Zone

| exp_id | Kịch bản | Nhãn / Zone | Cửa sổ | IForest | Rule | Hybrid | Cảnh báo RT | Trễ phát hiện | Zone `margin=0.15` | Zone hiện tại (`0.03`) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| #10 | L4 | leak / zone2 | 52 | 52 | 52 | 52 | 50 | 3s | 15/52 | **52/52** |
| #11 | L5 | leak / main | 59 | 59 | 59 | 59 | 57 | 3s | 59/59 | **59/59** |
| #12 | N0 | normal / none | 57 | 57 | 0 | 0 | 0 | — | — | **—** |
| #13 | N2 | normal / none | 145 | 124 | 0 | 0 | 0 | — | — | **—** |
| #3 | N1 | normal / none | 82 | 20 | 0 | 0 | 0 | — | — | **—** |
| #6 | L1 | leak / zone1 | 63 | 60 | 63 | 60 | 55 | 3s | 0/63 | **39/63** |
| #7 | L3 | leak / zone1 | 51 | 46 | 51 | 46 | 39 | 3s | 0/51 | **51/51** |
| #8 | L2 | leak / zone2 | 56 | 56 | 56 | 56 | 54 | 3s | 0/56 | **15/56** |

## 4. Tổng hợp độ chính xác định vị Zone (5 phiên rò L1–L5)

| Cấu hình định vị | Đúng chính xác | Rơi an toàn về `main` | Nhầm nhánh đối diện |
| :--- | :---: | :---: | :---: |
| Ngưỡng cũ (`margin = 0.15`) | 74/281 (26.3%) | 207 | 0 |
| Ngưỡng hiện tại (`margin = 0.03`) | **216/281 (76.9%)** | 65 | **0** |
