from flask import Flask, request, render_template_string, jsonify
import sqlite3
import os
from datetime import datetime

app = Flask(__name__)
DATABASE = "sms.db"

# ============ 数据库初始化 ============
def init_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS sms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_num TEXT,
            to_num TEXT,
            text TEXT,
            received_at TEXT,
            ip TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ============ HTML 模板 ============
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SMS Receiver - {{ number }}</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #f5f5f5;
            padding: 20px;
            line-height: 1.6;
        }
        .container { max-width: 800px; margin: 0 auto; }
        h1 { font-size: 24px; margin-bottom: 8px; color: #1a1a1a; }
        .subtitle { color: #666; margin-bottom: 20px; font-size: 14px; }
        .sms-card {
            background: white;
            border-radius: 12px;
            padding: 16px;
            margin-bottom: 12px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            border-left: 4px solid #0066cc;
        }
        .sms-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }
        .from-num {
            font-weight: 600;
            color: #0066cc;
            font-size: 15px;
        }
        .time {
            color: #999;
            font-size: 12px;
        }
        .sms-text {
            color: #333;
            font-size: 15px;
            word-break: break-word;
        }
        .empty {
            text-align: center;
            color: #999;
            padding: 60px 20px;
        }
        .badge {
            display: inline-block;
            background: #e3f2fd;
            color: #0066cc;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 12px;
            margin-left: 8px;
        }
        .api-info {
            background: #fff3e0;
            border-radius: 8px;
            padding: 12px;
            margin-bottom: 20px;
            font-size: 13px;
            color: #e65100;
        }
        code {
            background: #f0f0f0;
            padding: 2px 6px;
            border-radius: 4px;
            font-family: monospace;
            font-size: 13px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>📱 SMS Receiver</h1>
        <p class="subtitle">实时接收发送到 <strong>+{{ number }}</strong> 的短信 <span class="badge">{{ count }} 条</span></p>

        <div class="api-info">
            <strong>Webhook 地址：</strong><code>{{ webhook_url }}</code><br>
            <strong>API 地址：</strong><code>{{ api_url }}</code>
        </div>

        {% if messages %}
            {% for sms in messages %}
            <div class="sms-card">
                <div class="sms-header">
                    <span class="from-num">📩 {{ sms.from_num }}</span>
                    <span class="time">{{ sms.received_at }}</span>
                </div>
                <div class="sms-text">{{ sms.text }}</div>
            </div>
            {% endfor %}
        {% else %}
            <div class="empty">
                <p>暂无短信</p>
                <p style="font-size: 13px; margin-top: 8px;">发送一条短信到 +{{ number }} 即可在此显示</p>
            </div>
        {% endif %}
    </div>
</body>
</html>
"""

# ============ 路由 ============

@app.route("/api/sms", methods=["POST"])
def receive_sms():
    """接收 Crazytel Webhook"""
    data = request.get_json(silent=True) or request.form.to_dict()

    from_num = data.get("from", "Unknown")
    to_num = data.get("to", "Unknown")
    text = data.get("text", "")
    ip = request.remote_addr

    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute(
        "INSERT INTO sms (from_num, to_num, text, received_at, ip) VALUES (?, ?, ?, ?, ?)",
        (from_num, to_num, text, datetime.now().strftime("%Y/%m/%d %H:%M:%S"), ip)
    )
    conn.commit()
    conn.close()

    print(f"[SMS Received] From: {from_num} To: {to_num} Text: {text}")
    return "OK", 200


@app.route("/<number>")
def show_sms(number):
    """展示短信页面（类似 sms-australia.top）"""
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute(
        "SELECT from_num, to_num, text, received_at FROM sms WHERE to_num = ? ORDER BY id DESC LIMIT 100",
        (number,)
    )
    rows = c.fetchall()
    conn.close()

    messages = [
        {"from_num": r[0], "to_num": r[1], "text": r[2], "received_at": r[3]}
        for r in rows
    ]

    base_url = request.url_root.rstrip("/")
    return render_template_string(
        HTML_TEMPLATE,
        number=number,
        messages=messages,
        count=len(messages),
        webhook_url=f"{base_url}/api/sms",
        api_url=f"{base_url}/api/sms/{number}"
    )


@app.route("/api/sms/<number>")
def api_sms(number):
    """JSON API 接口"""
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute(
        "SELECT from_num, to_num, text, received_at FROM sms WHERE to_num = ? ORDER BY id DESC LIMIT 100",
        (number,)
    )
    rows = c.fetchall()
    conn.close()

    return jsonify([
        {"from": r[0], "to": r[1], "text": r[2], "time": r[3]}
        for r in rows
    ])


@app.route("/")
def index():
    return """
    <h1>SMS Receiver Service</h1>
    <p>访问 /<number> 查看短信，例如 /61480882652</p>
    <p>POST /api/sms 接收 Crazytel Webhook</p>
    """


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))