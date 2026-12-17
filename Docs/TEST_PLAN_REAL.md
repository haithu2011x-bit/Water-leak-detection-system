# Kế hoạch thu dữ liệu THẬT — mô hình 1 bơm, 2 nhánh

## 1. Cấu hình vật lý cố định

Mô hình gồm **1 bơm DC 12V và 3 cảm biến lưu lượng YF-S401**. Không có cảm biến áp suất và không lắp thêm van khóa trên các đường hồi.

Nhìn theo chiều từ máy bơm tới bể hứng nước rò:

| Sensor | Vị trí | GPIO ESP32 | Trường dữ liệu |
|---|---|---:|---|
| S0 | Ống chính sau bơm, trước chữ T chia nhánh | 25 | `flow_main` |
| S1 | Nhánh trái, sau van rò trái | 26 | `flow_z1` |
| S2 | Nhánh phải, sau van rò phải | 27 | `flow_z2` |

Hai van tạo rò nằm **trước** cảm biến nhánh tương ứng: van rò trái trước S1 và van rò phải trước S2. Khi đóng cả hai van rò, nước vẫn tuần hoàn qua đồng thời hai nhánh; khi đó:

`Residual = flow_main - flow_z1 - flow_z2 ≈ 0`

Khi mở van rò trái, residual dự kiến tăng và lưu lượng đo tại S1 giảm mạnh hơn S2. Mở van rò phải thì S2 giảm mạnh hơn S1. Mở đồng thời hai van có thể làm cả hai nhánh cùng giảm. Đây là tín hiệu nghi ngờ để kiểm tra thực địa, không phải bằng chứng duy nhất xác nhận rò rỉ.

## 2. Trước khi thử

1. Kiểm tra các ren/kẹp/ống và sàn khô; adapter và laptop tránh xa nước.
2. Chụp ảnh sơ đồ vị trí S0/S1/S2, hai van rò và hai đầu hồi; xác nhận S1 ở nhánh trái, S2 ở nhánh phải, mỗi sensor nằm sau van rò cùng nhánh.
3. Kiểm tra phần điện trước khi nối: **ESP32 GPIO chỉ phù hợp mức logic 3,3V**; xác minh điện áp SIGNAL cảm biến và xử lý hạ mức khi cần. Dùng nguồn DC thấp áp phù hợp.
4. Hiệu chuẩn ba cảm biến bằng công cụ `tools/flow_calibration.py`; ưu tiên phép đo đồng thời hai nhánh theo `flow_path = BOTH` trong `Docs/QUY_TRINH_HIEU_CHUAN.md`.
5. Dừng `fake_sensor`, xác nhận ESP32 thật đang publish; chạy collector và kiểm tra telemetry v2.
6. Dùng Dashboard `dashboard/experiment_app.py` để bắt đầu/kết thúc từng phiên. Có thể dùng CLI tương đương: `python tools/experiment_log.py start --code ... --confirm-real --note "..."`, sau mỗi phiên chạy `stop`.

## 3. Ma trận kịch bản — khớp `tools/experiment_log.py`

| Mã | Nhãn | Zone trong logger | Mô tả kịch bản |
|---|---|---|---|
| N0 | normal | none | Bơm tắt / không có dòng chảy |
| N1 | normal | both | Tuần hoàn bình thường ổn định (đóng cả 2 van rò) |
| N2 | normal | both | Bật/tắt bơm ngắt quãng (đóng cả 2 van rò) |
| N3 | normal | both | Tuần hoàn bình thường kéo dài (kiểm tra báo giả) |
| L1 | leak | z1 | Rò nhỏ nhánh trái S1 (mở hé van rò trái) |
| L2 | leak | z2 | Rò nhỏ nhánh phải S2 (mở hé van rò phải) |
| L3 | leak | z1 | Rò vừa/lớn nhánh trái S1 (mở rộng van rò trái) |
| L4 | leak | z2 | Rò vừa/lớn nhánh phải S2 (mở rộng van rò phải) |
| L5 | leak | main | Rò đồng thời cả 2 nhánh (mở cả 2 van rò) |
| F1 | fault | unknown | Lỗi cảm biến / ngắt tín hiệu |

Không dùng kịch bản N4 hoặc kịch bản normal chỉ mở một nhánh: chúng không thuộc danh mục `SCENARIOS` hiện tại và không phản ánh trạng thái tuần hoàn bình thường của mô hình hai nhánh. Trong N1–N3, đóng cả hai van rò nhưng giữ nguyên đường tuần hoàn của cả hai nhánh.

Lặp các kịch bản trong điều kiện bơm/van có thể tái lập; ghi rõ trạng thái bơm, độ mở van, thời điểm bắt đầu rò và thể tích nước thu được. Tách các phiên thực nghiệm; không dùng cùng một `experiment_id` ở cả tập huấn luyện và tập validation.

## 4. Giới hạn nhận dạng cần nêu trong báo cáo

- S0 đo tổng lưu lượng trước điểm chia nhánh; S1 và S2 đo lưu lượng từng nhánh sau van rò.
- Residual chỉ có ý nghĩa định lượng sau khi các cảm biến được hiệu chuẩn và dòng chảy đủ ổn định.
- Quy tắc so sánh mức sụt của S1/S2 chỉ đưa ra **zone nghi ngờ**. Các trạng thái bơm chuyển tiếp, thay đổi đường ống, nhiễu cảm biến hoặc sai lệch hiệu chuẩn có thể ảnh hưởng kết quả.
- Với ba cảm biến lưu lượng, không tuyên bố định vị chính xác theo mét hoặc khẳng định mọi tình huống sử dụng nước hợp lệ đều phân biệt được với rò rỉ. Cần đối chiếu hiện trường và ghi nhận bất định.

## 5. Lưu trữ và đưa phiên đo vào AI

Sau khi kết thúc từng phiên, vào tab **Lịch sử & chất lượng** của `dashboard/experiment_app.py`, chọn đúng phiên và dùng chức năng **Xuất bộ dữ liệu phiên đã hoàn tất**. Xuất từng phiên thành một CSV riêng; không ghép thủ công các `experiment_id` vào cùng một phiên.

Đối với `ai/train_real.py`:
- Chỉ dùng các phiên normal đã xác nhận là dữ liệu thật làm `--train` và `--validation`; hai nhóm phải có `experiment_id` khác nhau.
- Có thể đưa nhiều CSV phiên normal vào mỗi nhóm. Không dùng một phiên ở cả hai nhóm.
- Các phiên N0 (bơm tắt) và phần bơm tắt trong N2 có thể được giữ trong dữ liệu huấn luyện; baseline zone sẽ ưu tiên các mẫu có `flow_main >= 0.3` để mô tả trạng thái có dòng chảy.
- Giữ các phiên leak độc lập để đánh giá theo quy trình phù hợp; `train_real.py` ở chế độ mặc định chỉ nhận phiên normal.
- Không train trên dữ liệu giả lập, không sửa/xóa lịch sử `water.db`, không tự phê duyệt model. Candidate sinh ra vẫn cần đánh giá leak/normal độc lập và phê duyệt của người vận hành.

Ví dụ chạy sau khi đã xuất các CSV thật:

```powershell
python ai/train_real.py --train data/real_exports/N1_a.csv data/real_exports/N2_a.csv --validation data/real_exports/N1_b.csv --model-out ai/iforest_real_candidate.joblib --meta-out ai/iforest_real_candidate_meta.json
```

## 6. Dữ liệu phải lưu sau mỗi lần thử

- Mã scenario; thời điểm bắt đầu/kết thúc UTC; thời điểm mở/đóng van rò; trạng thái bơm; ghi chú đường ống.
- Thể tích nước thu được, ảnh/video sơ đồ và vị trí thu nước; sự cố mất kết nối hoặc tín hiệu cảm biến.
- Giữ file CSV gốc của từng phiên và ghi nhận phiên bản firmware, hệ số hiệu chuẩn đang dùng.
- Đảm bảo mẫu đầu/cuối ổn định; ghi rõ giai đoạn chuyển tiếp, không gán nhãn sai cho các mẫu đó.
