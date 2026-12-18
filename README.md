# Ahaka Ma Sói VIP

Game Ma Sói web: 1 người chơi ghép trận với 15 AI, đủ vai Sói Chúa, Ma Sói,
Tiên Tri, Phù Thủy, Bảo Vệ, Thợ Săn, Thần Tình Yêu, Kẻ Ngốc, Già Làng, Dân Làng.
AI chat thảo luận như người thật bằng DeepSeek API, có bộ não dự phòng khi chưa có key.

## Chạy local
```bash
python3 app.py   # mở http://localhost:10000
```

## Deploy Render
Blueprint dùng `render.yaml` (Free, Singapore). Đặt biến môi trường
`DEEPSEEK_API_KEY` trên Render để AI chat thật cho mọi người chơi,
hoặc người chơi tự dán key trong giao diện (key chỉ lưu ở trình duyệt của họ,
server không lưu).

Chỉ dùng thư viện chuẩn Python, không cần cài package.
