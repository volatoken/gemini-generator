# Gemini Multi-Account Image Generator

Hệ thống tự động tạo ảnh từ Google Labs Flow sử dụng nhiều tài khoản Gemini Student Pro.

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![React](https://img.shields.io/badge/React-18-61dafb.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)

## ✨ Tính năng

- 🔐 **Quản lý nhiều tài khoản** với encrypted credentials
- 🔄 **Account rotation** với rate limiting (~100-1000 ảnh/ngày/account)
- 📝 **25+ preset prompts** tiếng Anh + import từ TXT/Excel
- 🖼️ **Priority queue** xử lý song song với retry logic
- 🌐 **Browser automation** với Playwright
- 🎨 **Modern UI** với React + Tailwind CSS

## 📦 Cài đặt

### Prerequisites

- Python 3.9+
- Node.js 18+
- Git

### Backend

```bash
cd src/backend
pip install -r requirements.txt
playwright install chromium
```

### Frontend

```bash
cd src/frontend
npm install
```

## 🚀 Chạy ứng dụng

### Backend (Terminal 1)

```bash
cd src/backend
python app.py
```

Server chạy tại: http://localhost:5000

### Frontend (Terminal 2)

```bash
cd src/frontend
npm run dev
```

App chạy tại: http://localhost:3000

## 📁 Cấu trúc dự án

```
gemini-generator/
├── src/
│   ├── backend/
│   │   ├── app.py                 # Flask API server
│   │   ├── requirements.txt
│   │   └── gemini/
│   │       ├── gemini_account_manager.py   # Account management
│   │       ├── gemini_service.py           # Main service
│   │       ├── gemini_worker.py            # Browser automation
│   │       ├── image_queue.py              # Priority queue
│   │       └── prompt_manager.py           # Prompt library
│   └── frontend/
│       ├── src/
│       │   └── App.jsx            # React app
│       ├── package.json
│       └── vite.config.js
├── .gitignore
├── LICENSE
└── README.md
```

## 🔌 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/accounts` | GET/POST | Quản lý tài khoản |
| `/api/prompts` | GET/POST | Quản lý prompts |
| `/api/prompts/import` | POST | Import từ file |
| `/api/generate` | POST | Tạo ảnh từ prompt |
| `/api/queue` | GET | Trạng thái queue |
| `/api/start` | POST | Bắt đầu workers |
| `/api/stop` | POST | Dừng workers |

## 📖 Hướng dẫn sử dụng

1. **Thêm tài khoản**: Vào tab Accounts → Add Account → Nhập email
2. **Login thủ công**: Browser sẽ mở để bạn đăng nhập Google
3. **Chọn prompt**: Từ thư viện hoặc nhập mới
4. **Generate**: Nhấn Generate và theo dõi queue

## ⚙️ Cấu hình

Tạo file `.env` trong `src/backend/`:

```env
GEMINI_MASTER_KEY=your-secret-key
MAX_WORKERS=2
HEADLESS=false
```

## 🤝 Contributing

Pull requests are welcome. For major changes, please open an issue first.

## 📄 License

[MIT](LICENSE)
