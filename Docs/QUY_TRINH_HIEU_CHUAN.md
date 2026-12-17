# Quy trình đo và hiệu chuẩn thực tế — 3 cảm biến YF-S401

## I. Mô hình vật lý và nguyên tắc hiệu chuẩn

Mô hình cố định gồm **1 bơm DC 12V, 3 cảm biến lưu lượng YF-S401 và 2 van tạo rò**. Không có cảm biến áp suất và không lắp thêm van khóa trên các đường hồi.

Nhìn theo chiều từ máy bơm tới bể hứng nước rò:

- **S0 / MAIN / GPIO25:** trên ống chính sau bơm, trước chữ T chia nhánh.
- **S1 / Z1 / GPIO26:** nhánh trái, đặt **sau van rò trái**.
- **S2 / Z2 / GPIO27:** nhánh phải, đặt **sau van rò phải**.

Hai van rò nằm trước S1 và S2. Đóng cả hai van rò không làm ngừng tuần hoàn: nước vẫn đi đồng thời qua hai nhánh rồi về các đầu hồi. Trong trạng thái bình thường ổn định:

`V_MAIN ≈ V_Z1 + V_Z2`

và `flow_main ≈ flow_z1 + flow_z2`. Quy trình hiệu chuẩn chính vì vậy là đo **đồng thời cả hai nhánh**, với `flow_path = BOTH`.

Mỗi lượt BOTH cần hứng đồng thời hai đầu ống hồi vào **hai cốc chia vạch riêng biệt**, trong cùng một khoảng thời gian. Thể tích dùng cho dòng MAIN là tổng hai cốc:

`V_MAIN = V_Z1 + V_Z2`

Không bịt hoặc khóa đường hồi khi bơm đang chạy. Không thêm van khóa đường hồi để phục vụ phép đo.

## II. Hệ số xung/lít và cách ghi một lượt BOTH

Firmware đếm xung độc lập cho cả ba cảm biến và hiển thị các mốc `TOTAL M`, `TOTAL Z1`, `TOTAL Z2`. Đọc mốc bắt đầu và kết thúc trong cùng một phiên chạy để tính số xung từng cảm biến:

`pulses = pulses_end - pulses_start`

Hệ số cho từng sensor được tính riêng từ các lượt CAL:

`PULSES_PER_LITER = tổng xung của sensor / tổng thể tích thực đi qua sensor (L)`

Với một lượt BOTH:

- Dòng `MAIN`: `volume_ml` bằng tổng thể tích đo được ở hai cốc Z1 và Z2.
- Dòng `Z1`: `volume_ml` bằng thể tích trong cốc của đầu hồi nhánh trái.
- Dòng `Z2`: `volume_ml` bằng thể tích trong cốc của đầu hồi nhánh phải.
- Cả ba dòng có cùng `run_id`, `phase` và `duration_sec`; mỗi sensor ghi cặp `pulses_start`/`pulses_end` riêng.

Công cụ kiểm tra chéo tổng thể tích MAIN với Z1+Z2; chênh lệch tương đối trên 2% sẽ được ghi cảnh báo để kiểm tra lại phép đo và thời điểm đọc.

### Trình tự cho một lượt BOTH

1. Kiểm tra ống, khớp nối, chiều sensor và tín hiệu logic 0–3,3V vào ESP32. Dùng nguồn DC 12V phù hợp cho bơm; giữ phần điện tránh xa nước.
2. Đặt `CALIBRATION_MODE = true`; mở Serial Monitor ở 115200 baud. Đóng cả hai van rò, bảo đảm hai đường tuần hoàn/đường hồi đều thông suốt.
3. Đặt hai cốc chia vạch tại hai đầu ống hồi tương ứng Z1 và Z2. Không bóp, bịt hoặc thay đổi tiết diện ống hồi.
4. Ghi đồng thời mốc xung bắt đầu của MAIN, Z1, Z2 và bắt đầu tính thời gian. Hứng nước ở hai cốc trong cùng khoảng đo, khi dòng chảy đã ổn định.
5. Kết thúc việc hứng ở cùng thời điểm, dừng đồng hồ và ghi mốc xung kết thúc của cả ba sensor. Đọc thể tích riêng từng cốc; tính `V_MAIN = V_Z1 + V_Z2`.
6. Nếu nước bị thất thoát ngoài hai cốc, cốc tràn, thay đổi đường ống hoặc thời điểm bắt đầu/kết thúc không đồng bộ, không dùng lượt đó; ghi chú và đo lại.
7. Nhập ba dòng MAIN/Z1/Z2 cùng `run_id` vào CSV. Không điền số liệu ước lượng hoặc số minh họa.

## III. Số lượt và kiểm tra độc lập

- Thực hiện tối thiểu **3 lượt CAL** đồng thời: `CAL01`, `CAL02`, `CAL03`; mỗi lượt gồm đủ MAIN, Z1, Z2.
- Thực hiện ít nhất **1 lượt CHECK độc lập**: `CHECK01`, cũng gồm đủ MAIN, Z1, Z2. Không dùng CHECK để tính hệ số.
- Giữ nguyên điều kiện van rò đóng trong các lượt hiệu chuẩn bình thường. Duy trì dòng ổn định và thể tích đo được nằm trong dải công cụ khuyến nghị `0.3–6 L/min`; các lượt ngoài dải sẽ được cảnh báo và cần xem xét trước khi dùng để chứng minh độ chính xác.
- Xem cảnh báo sai lệch thể tích MAIN so với Z1+Z2, độ biến thiên hệ số giữa các lượt CAL và sai số CHECK. Mốc 2% (đối chiếu thể tích) và 5% (cảnh báo trong báo cáo hệ số) là ngưỡng kiểm tra của quy trình, không phải cam kết sai số từ nhà sản xuất.

### Phép đo phụ Z1_ONLY / Z2_ONLY

`Z1_ONLY` và `Z2_ONLY` chỉ là lựa chọn phụ nếu cơ cấu hiện có cho phép cô lập nhánh một cách an toàn mà **không lắp thêm van khóa đường hồi và không thay đổi mô hình vật lý đã chốt**. Không có điều kiện cô lập nhánh sẵn có thì không thực hiện phép đo phụ; dùng BOTH làm phương pháp chính.

## IV. Điền template và chạy công cụ

Template chuẩn nằm tại `Docs/calibration_trials_template.csv`: 12 dòng, gồm 3 lượt CAL và 1 lượt CHECK, mỗi lượt có ba sensor MAIN/Z1/Z2 và `flow_path = BOTH`. Bốn cột đo `volume_ml,pulses_start,pulses_end,duration_sec` để trống cho đến khi có số đo thật.

1. Sao chép template thành file dữ liệu riêng, ví dụ `data/calibration/calibration_trials.csv`. Không ghi số đo thật đè lên template mẫu.
2. Điền đủ dữ liệu thật theo từng lượt và kiểm tra `V_MAIN = V_Z1 + V_Z2`.
3. Kiểm tra cấu trúc template hoặc file đã nhập:

```powershell
python tools/flow_calibration.py check --input Docs/calibration_trials_template.csv
```

4. Khi CSV đã có đủ các lượt đo thật, tính hệ số và lưu báo cáo:

```powershell
python tools/flow_calibration.py report --input data/calibration/calibration_trials.csv --output data/calibration/ket_qua_hieu_chuan.txt
```

5. Đọc toàn bộ cảnh báo; không dùng hệ số nếu dữ liệu đo chưa đầy đủ hoặc chưa được kiểm tra.
6. Công cụ chỉ xuất các hằng số tham khảo; không sửa firmware tự động. Chỉ cập nhật `PULSES_PER_LITER_MAIN/Z1/Z2` sau khi người vận hành xem xét và xác nhận kết quả hiệu chuẩn thật.

## V. Lưu trữ và an toàn dữ liệu

- Lưu CSV gốc, ảnh sơ đồ ống, vị trí sensor/van, ngày thử, điều kiện bơm/van, ghi chú dụng cụ đo và phiên bản firmware.
- Không tạo dữ liệu đo giả, không tự huấn luyện model từ các file hiệu chuẩn và không sửa hoặc xóa lịch sử `water.db` để thực hiện hiệu chuẩn.
- Giữ dữ liệu CAL và CHECK tách biệt; dành các phiên thực nghiệm leak/normal độc lập cho đánh giá AI sau này.
