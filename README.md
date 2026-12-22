# Quản lý đơn hàng (IT-ERP Test)

Ứng dụng web nhỏ quản lý đơn hàng và báo cáo doanh thu theo ngày, xây dựng bằng **Python + Django 5.2 + SQLite**.

## 1. Tính năng đáp ứng đề bài

- **Đơn hàng** gồm: Khách hàng, Mặt hàng, Số lượng, Đơn giá, Thành tiền, Trạng thái, Ngày tạo.
- **Kiểm tra ở server (nhiều lớp: Form + Service + Model + CheckConstraint DB):**
  - `số lượng` và `đơn giá` bắt buộc **lớn hơn 0**.
  - `thành tiền = số lượng × đơn giá` do **server tự tính** bằng `Decimal` (tránh sai số số thực); mọi giá trị `total_amount` client gửi lên đều bị bỏ qua/tính lại.
  - Đơn mới tạo **bắt buộc** ở trạng thái **Mới**.
  - Chỉ cho phép chuyển trạng thái: `Mới → Đã giao` hoặc `Mới → Hủy`.
  - Đơn ở trạng thái **Đã giao** hoặc **Hủy** bị khóa: **không thể chỉnh sửa, không thể đổi trạng thái, không thể xóa** (cả qua web view, service, model `save()`/`delete()` lẫn Django Admin).
- **Báo cáo doanh thu theo ngày (`/reports/daily-revenue/`):**
  - Mỗi ngày 1 dòng gồm: **Ngày tạo đơn**, **Số đơn đã giao**, **Tổng thành tiền**.
  - Chỉ tính các đơn có trạng thái **Đã giao**.
  - Gom nhóm theo **ngày tạo đơn** theo múi giờ Việt Nam (`Asia/Ho_Chi_Minh`).
- **Giao diện web đủ dùng** (không dùng CDN ngoài, chạy offline hoàn toàn):
  - Danh sách đơn hàng + lọc theo trạng thái (`/`).
  - Tạo đơn (`/orders/new/`) có dòng xem trước *tạm tính* (server vẫn tính lại khi lưu).
  - Chi tiết đơn, sửa đơn (khi `Mới`), đổi trạng thái (`/orders/<id>/`).
  - Báo cáo doanh thu theo ngày (`/reports/daily-revenue/`).
- **Test tự động** bao phủ validation model, service, ràng buộc chuyển trạng thái, khóa đơn, báo cáo doanh thu (gồm cả mốc qua nửa đêm UTC vs `+07:00`) và HTTP view.

## 2. Cách cài đặt và chạy

### Yêu cầu
- Python 3.11+ (đã test trên Python 3.12)

### Cài đặt trên Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

### Cài đặt trên macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Mở trình duyệt tại: `http://127.0.0.1:8000/`

### Chạy test tự động
```bash
python manage.py test -v 2
```

### (Tuỳ chọn) Dùng Django Admin
```bash
python manage.py createsuperuser
# Truy cập http://127.0.0.1:8000/admin/
```

## 3. Cấu trúc mã nguồn

```text
config/                 # Cấu hình dự án Django (settings, urls)
orders/
  models.py             # Model Order, OrderStatus, ALLOWED_TRANSITIONS, clean/save/delete, DB constraints
  services.py           # Nghiệp vụ tập trung: tạo, sửa, chuyển trạng thái, báo cáo doanh thu
  forms.py              # OrderForm (chỉ mở customer, item, quantity, unit_price)
  views.py              # Các view danh sách, tạo, chi tiết, sửa, đổi trạng thái, báo cáo
  urls.py               # Định tuyến URL
  admin.py              # Cấu hình Django Admin (khóa sửa/xóa đơn đã chốt)
  tests.py              # Bộ test tự động
  templates/orders/     # Giao diện HTML
  static/orders/        # CSS thuần
  templatetags/         # Filter định dạng tiền VNĐ
```

## 4. Các giả định đã đặt

1. **Số lượng** là số nguyên dương (`PositiveIntegerField >= 1`).
2. **Đơn giá & thành tiền** dùng `Decimal` (VNĐ, tối đa 2 chữ số thập phân) để tránh sai số floating-point.
3. **Múi giờ báo cáo:** `Asia/Ho_Chi_Minh` (`+07:00`). Ngày báo cáo lấy theo `created_at` (ngày tạo đơn), không phải thời điểm giao hàng.
4. **Ngày không có đơn Đã giao** sẽ không hiển thị trong bảng báo cáo.
5. **Chính sách xóa đơn:** không cho xóa đơn đã ở trạng thái `Đã giao` hoặc `Hủy` nhằm giữ lịch sử đối soát doanh thu.
6. **Không thêm đăng nhập/phân quyền** ở giao diện chính vì đề bài không yêu cầu (giữ phạm vi gọn, dễ chạy thử).
7. **Mỗi đơn một mặt hàng** theo đúng phạm vi tối thiểu của đề.
8. **Chỉnh sửa dữ liệu qua ORM/Service:** quy tắc nghiệp vụ chạy qua `full_clean()`/`save()`/`delete()`. Lưu ý riêng `QuerySet.update()` / `bulk_create()` của Django bỏ qua hook model — mọi luồng trong ứng dụng đều đi qua `services.py`.

## 5. Phần chưa làm xong / hướng mở rộng

- Chưa có lọc báo cáo doanh thu theo khoảng ngày (`từ ngày` – `đến ngày`) hoặc xuất CSV/Excel.
- Chưa tách bảng `Customer` / `Item` riêng hay hỗ trợ nhiều dòng hàng (`OrderItem`) trên một đơn.
- Chưa có REST API JSON riêng (hiện dùng form HTML chuẩn của Django; có thể thêm Django REST Framework nhanh khi cần).
- Chưa có phân quyền người dùng (nhân viên tạo đơn vs quản lý duyệt/hủy).
- `SECRET_KEY` mặc định chỉ dành cho môi trường phát triển/demo; khi deploy production cần truyền qua biến môi trường `DJANGO_SECRET_KEY` và đặt `DJANGO_DEBUG=0`.
