"""
매일경제 뉴스 메일링 웹앱
Flask 서버 - 이메일 입력 후 버튼 클릭으로 발송
"""

import os
import smtplib
import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
from flask import Flask, request, jsonify, render_template_string
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

GMAIL_USER   = os.getenv("GMAIL_USER")
GMAIL_APP_PW = os.getenv("GMAIL_APP_PW")

RSS_SECTIONS = [
    {"name": "경제",   "url": "https://www.mk.co.kr/rss/30000001/"},
    {"name": "주식",   "url": "https://www.mk.co.kr/rss/50200011/"},
    {"name": "부동산", "url": "https://www.mk.co.kr/rss/50400012/"},
]

MAX_ARTICLES = 5

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

HTML_PAGE = """<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>매일경제 뉴스 브리핑</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Malgun Gothic', Arial, sans-serif;
      background: #f0f4f8;
      display: flex;
      justify-content: center;
      align-items: center;
      min-height: 100vh;
      padding: 20px;
    }
    .card {
      background: white;
      border-radius: 16px;
      padding: 40px;
      max-width: 480px;
      width: 100%;
      box-shadow: 0 4px 24px rgba(0,0,0,0.1);
      text-align: center;
    }
    .logo { font-size: 48px; margin-bottom: 12px; }
    h1 { font-size: 22px; color: #0057a8; margin-bottom: 8px; }
    p.desc { font-size: 14px; color: #666; margin-bottom: 28px; line-height: 1.6; }
    .sections {
      display: flex;
      gap: 8px;
      justify-content: center;
      margin-bottom: 28px;
      flex-wrap: wrap;
    }
    .tag {
      background: #e8f0fe;
      color: #0057a8;
      padding: 4px 12px;
      border-radius: 20px;
      font-size: 13px;
    }
    input[type="email"] {
      width: 100%;
      padding: 14px 16px;
      border: 2px solid #ddd;
      border-radius: 10px;
      font-size: 15px;
      outline: none;
      transition: border-color .2s;
      margin-bottom: 12px;
    }
    input[type="email"]:focus { border-color: #0057a8; }
    button {
      width: 100%;
      padding: 14px;
      background: #0057a8;
      color: white;
      border: none;
      border-radius: 10px;
      font-size: 16px;
      font-weight: bold;
      cursor: pointer;
      transition: background .2s;
    }
    button:hover { background: #004490; }
    button:disabled { background: #aaa; cursor: not-allowed; }
    .msg {
      margin-top: 16px;
      padding: 12px;
      border-radius: 8px;
      font-size: 14px;
      display: none;
    }
    .msg.success { background: #e6f4ea; color: #1e7e34; }
    .msg.error   { background: #fdecea; color: #c0392b; }
    .spinner {
      display: inline-block;
      width: 18px; height: 18px;
      border: 3px solid rgba(255,255,255,.4);
      border-top-color: white;
      border-radius: 50%;
      animation: spin .8s linear infinite;
      vertical-align: middle;
      margin-right: 6px;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
  </style>
</head>
<body>
  <div class="card">
    <div class="logo">📊</div>
    <h1>매일경제 뉴스 브리핑</h1>
    <p class="desc">이메일 주소를 입력하고 버튼을 누르면<br>경제·주식·부동산 최신 뉴스를 보내드립니다.</p>
    <div class="sections">
      <span class="tag">📈 경제</span>
      <span class="tag">💹 주식</span>
      <span class="tag">🏠 부동산</span>
    </div>
    <input type="email" id="email" placeholder="이메일 주소 입력" />
    <button id="btn" onclick="send()">뉴스 브리핑 받기</button>
    <div class="msg" id="msg"></div>
  </div>

  <script>
    async function send() {
      const email = document.getElementById('email').value.trim();
      if (!email) { showMsg('이메일 주소를 입력해 주세요.', 'error'); return; }

      const btn = document.getElementById('btn');
      btn.disabled = true;
      btn.innerHTML = '<span class="spinner"></span>뉴스 수집 중... (30초 소요)';
      hideMsg();

      try {
        const res = await fetch('/send', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email })
        });
        const data = await res.json();
        if (res.ok) {
          showMsg('✅ ' + email + ' 로 발송됐습니다!', 'success');
        } else {
          showMsg('❌ 오류: ' + data.error, 'error');
        }
      } catch (e) {
        showMsg('❌ 네트워크 오류가 발생했습니다.', 'error');
      } finally {
        btn.disabled = false;
        btn.innerHTML = '뉴스 브리핑 받기';
      }
    }

    function showMsg(text, type) {
      const el = document.getElementById('msg');
      el.textContent = text;
      el.className = 'msg ' + type;
      el.style.display = 'block';
    }
    function hideMsg() {
      document.getElementById('msg').style.display = 'none';
    }

    document.getElementById('email').addEventListener('keydown', e => {
      if (e.key === 'Enter') send();
    });
  </script>
</body>
</html>"""


def fetch_rss(section):
    try:
        resp = requests.get(section["url"], headers=HEADERS, timeout=10)
        resp.raise_for_status()
    except Exception:
        return []

    articles = []
    try:
        root = ET.fromstring(resp.content)
        for item in root.findall(".//item")[:MAX_ARTICLES]:
            title = item.findtext("title", "").strip()
            link  = item.findtext("link", "").strip()
            desc  = item.findtext("description", "").strip()
            pub   = item.findtext("pubDate", "").strip()
            desc  = BeautifulSoup(desc, "html.parser").get_text(strip=True)[:200]
            if title and link:
                articles.append({"title": title, "url": link, "desc": desc, "pub": pub})
    except ET.ParseError:
        pass

    return articles


def build_html_email(articles_by_section):
    today = datetime.now().strftime("%Y년 %m월 %d일")
    section_blocks = ""

    for section_name, articles in articles_by_section.items():
        if not articles:
            continue
        items_html = ""
        for a in articles:
            items_html += f"""
            <div style="padding:12px 0;border-bottom:1px solid #eee;">
              <a href="{a['url']}" style="color:#0057a8;font-size:15px;font-weight:bold;text-decoration:none;">{a['title']}</a>
              <p style="margin:6px 0 0;font-size:13px;color:#555;line-height:1.6;">{a['desc']}</p>
              <p style="margin:4px 0 0;font-size:11px;color:#999;">{a['pub']}</p>
            </div>"""
        section_blocks += f"""
        <div style="margin-top:24px;">
          <h2 style="background:#0057a8;color:white;padding:8px 14px;border-radius:4px;font-size:15px;margin:0 0 4px;">{section_name}</h2>
          {items_html}
        </div>"""

    total = sum(len(v) for v in articles_by_section.values())

    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8"></head>
<body style="font-family:'Malgun Gothic',Arial,sans-serif;max-width:700px;margin:auto;padding:20px;color:#222;">
  <div style="background:#0057a8;color:white;padding:16px 20px;border-radius:8px 8px 0 0;">
    <h1 style="margin:0;font-size:22px;">📊 매일경제 뉴스 브리핑</h1>
    <p style="margin:6px 0 0;font-size:14px;opacity:.85;">{today} · 총 {total}개 기사</p>
  </div>
  <div style="padding:0 4px 20px;border:1px solid #ddd;border-top:none;border-radius:0 0 8px 8px;">
    {section_blocks}
  </div>
  <p style="font-size:11px;color:#999;text-align:center;margin-top:16px;">매일경제 RSS 기반 자동 수집 메일입니다.</p>
</body></html>"""


def send_email(recipient, html_body, today_str):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[매일경제] 뉴스 브리핑 ({today_str})"
    msg["From"]    = GMAIL_USER
    msg["To"]      = recipient
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_USER, GMAIL_APP_PW)
        server.sendmail(GMAIL_USER, recipient, msg.as_string())


@app.route("/")
def index():
    return render_template_string(HTML_PAGE)


@app.route("/send", methods=["POST"])
def send():
    data = request.get_json()
    recipient = data.get("email", "").strip()
    if not recipient or "@" not in recipient:
        return jsonify({"error": "올바른 이메일 주소를 입력해 주세요."}), 400

    articles_by_section = {}
    for section in RSS_SECTIONS:
        articles_by_section[section["name"]] = fetch_rss(section)

    today_str = datetime.now().strftime("%Y.%m.%d")
    html_body = build_html_email(articles_by_section)

    try:
        send_email(recipient, html_body, today_str)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
