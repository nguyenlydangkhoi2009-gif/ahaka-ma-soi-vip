# Ahaka Ma Sói VIP

Game Ma Sói web: 1 người chơi ghép trận với 15 AI, đủ vai Sói Chúa, Ma Sói,
Tiên Tri, Phù Thủy, Bảo Vệ, Thợ Săn, Thần Tình Yêu, Kẻ Ngốc, Già Làng, Dân Làng.
Mỗi lá bài và avatar AI đều có icon riêng tự tạo.

AI chơi thật theo trí nhớ riêng: mỗi AI có niềm tin riêng về từng người,
nhớ phiếu vote, người đã chết, lời nhận vai; tiên tri tự lộ diện tố sói,
sói nhận vơ tiên tri để dắt làng. Chat bằng Gemini API (`GEMINI_API_KEY`
trên Render hoặc key người chơi tự dán trong trình duyệt), chưa có key thì
AI suy luận bằng bộ não dự phòng dựa trên dữ kiện ván.

Ván chơi lưu trong database SQLite (`games.db`): reload trang hoặc server
khởi động lại vẫn khôi phục đúng chỗ dở dang. Lưu ý Render Free dùng đĩa tạm,
deploy bản mới sẽ xóa database.

## Chạy local
```bash
python3 app.py   # mở http://localhost:10000
```

## Deploy Render
Blueprint dùng `render.yaml` (Free, Singapore). Đặt biến môi trường
`GEMINI_API_KEY` (lấy miễn phí ở Google AI Studio) để AI chat thật.

Chỉ dùng thư viện chuẩn Python, không cần cài package.
