"""A stand-in for every service outside GigKavach: Telegram, the bank, two weather and two air-quality services, news and government alerts.

The system talks to it over HTTPS with its normal code. The test sets the weather, breaks services and plays the workers' phones through port 8099.
"""
import json
import re
import socket
import ssl
import threading
import time
import uuid
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

lock = threading.Condition()
rain, alert, news = {}, {}, {}  # "lat,lng" -> mm an hour; city -> headline; feed -> headline
broken = {}  # host -> refuse | 500 | garbage; telegram also: busy; razorpay also: lost
asked = {}  # host -> how many requests
updates, chats, log, listeners = [], {}, [], 0
bank = {}  # idempotency key -> payout
numbers = dict(update=int(time.time()) * 10, message=int(time.time()))  # Telegram never counts from the start again


def body_of(raw: bytes, kind: str) -> dict:
    if not kind.startswith("multipart"):
        return json.loads(raw or b"{}")
    found = {}
    for part in raw.split(b"--" + kind.split("boundary=")[1].encode())[1:-1]:
        head, _, value = part.strip(b"\r\n").partition(b"\r\n\r\n")
        name = re.search(rb'name="([^"]+)"', head)[1].decode()
        found[name] = f"<{len(value)} bytes>" if b"filename=" in head else value.decode()
    return {k: json.loads(v) if k in ("reply_markup", "media", "photo") and v[:1] in "{[" else v for k, v in found.items()}


def telegram(method: str, b: dict):
    global listeners
    if method == "getUpdates":
        if listeners:
            return 409, dict(ok=False, description="Conflict: terminated by other getUpdates request")
        listeners += 1
        try:
            updates[:] = [u for u in updates if u["update_id"] >= b.get("offset", 0)]
            lock.wait_for(lambda: updates or broken.get("api.telegram.org"), timeout=min(b.get("timeout", 0), 5))
            return 200, dict(ok=True, result=updates[:b.get("limit", 50)])
        finally:
            listeners -= 1
    chat, result = int(b.get("chat_id") or 0), True
    box = chats.setdefault(chat, {}) if chat else {}
    if method in ("sendMessage", "sendPhoto", "sendSticker"):
        numbers["message"] += 1
        i = numbers["message"]
        result = {"message_id": i, "sticker": {"file_id": "s"}}
    elif method.startswith("editMessage"):
        i = int(b["message_id"])
        if i not in box:
            return 400, dict(ok=False, description="Bad Request: message to edit not found")
    elif method == "deleteMessage":
        box.pop(int(b["message_id"]), None)
    if method.startswith(("send", "edit")) and method != "sendChatAction":
        text = b.get("text") or b.get("caption") or (b.get("media") or {}).get("caption") or ""
        if len(text) > (4096 if "text" in b else 1024):
            return 400, dict(ok=False, description="Bad Request: message is too long")
        box[i] = dict(id=i, text=text, buttons=[x for row in (b.get("reply_markup") or {}).get("inline_keyboard", []) for x in row],
                      picture="photo" in b or "card" in b, method=method, contact="keyboard" in (b.get("reply_markup") or {}))
        log.append(dict(chat=chat, id=i, method=method, text=text, at=time.time()))
    lock.notify_all()
    return 200, dict(ok=True, result=result)


def razorpay(method: str, path: str, query: dict, b: dict, key: str):
    if method == "POST":
        if key not in bank:
            bank[key] = dict(id=f"pout_{uuid.uuid4().hex[:14]}", status="processing", amount=b["amount"], reference_id=b["reference_id"], times=0)
        bank[key]["times"] += 1
        return bank[key]
    found = [p for p in bank.values() if p["reference_id"] == query["reference_id"][0]]
    for p in found:
        p["status"] = "processed"
    return dict(items=found)


def feed(titles: list) -> bytes:
    now = formatdate(time.time(), usegmt=True)
    items = "".join(f"<item><title>{t}</title><link>https://sachet.ndma.gov.in/x?identifier={n}</link><pubDate>{now}</pubDate></item>" for n, t in titles)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{items}</channel></rss>'.encode()


def ndma_page(titles) -> bytes:
    """The government site answers with a web page, whatever its address promises. This is its real shape."""
    now = formatdate(time.time(), usegmt=True)
    rows = "".join(f'<dd>\n<a href="https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier={n}">{t}</a>\n</dd>\n<dt>\n<br>\n'
                   f'<span class="comments">{now}</span>\n</dt>' for n, t in enumerate(titles, 1))
    return ('<html>\n<head>\n<META http-equiv="Content-Type" content="text/html; charset=UTF-8">\n</head>\n<body>\n'
            f'<a href="https://sachet.ndma.gov.in/">All India: CAP Disaster Alert Feeds</a>\n<dl>{rows}</dl></body></html>').encode()


class Outside(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def answer(self, status, body, kind="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        host, url = self.headers["Host"].split(":")[0], urlparse(self.path)
        q = parse_qs(url.query)
        with lock:
            asked[host] = asked.get(host, 0) + 1
            how = broken.get(host)
            if how == "refuse":
                self.close_connection = True
                self.connection.close()
                return
            if how == "500":
                return self.answer(500, b"<h1>Internal error</h1>", "text/html")
            if how == "garbage":
                return self.answer(200, b"<html>Please log in to this Wi-Fi", "text/html")
            if host == "api.telegram.org":
                method = url.path.rsplit("/", 1)[1]
                if how == "busy" and method.startswith(("send", "edit")):
                    return self.answer(429, dict(ok=False, description="Too Many Requests", parameters=dict(retry_after=3)))
                return self.answer(*telegram(method, body_of(raw, self.headers.get("Content-Type", ""))))
            if host == "api.razorpay.com":
                result = razorpay(self.command, url.path, q, json.loads(raw or b"{}"), self.headers.get("X-Payout-Idempotency"))
                if how == "lost" and self.command == "POST":  # the money left, but the answer never arrives
                    self.close_connection = True
                    self.connection.close()
                    return
                return self.answer(200, result)
            if host == "api.tomorrow.io":
                return self.answer(200, dict(data=dict(values=dict(precipitationIntensity=rain.get(q["location"][0], 0), temperature=26))))
            if host == "api.open-meteo.com":
                mm = rain.get(f"{q['latitude'][0]},{q['longitude'][0]}", 0)
                return self.answer(200, dict(current=dict(precipitation=mm / 4, interval=900, temperature_2m=26, time=time.strftime("%Y-%m-%dT%H:%M", time.gmtime()))))
            if host == "api.waqi.info":
                return self.answer(200, dict(data=dict(aqi=61)))
            if host == "air-quality-api.open-meteo.com":
                return self.answer(200, dict(current=dict(us_aqi=62)))
            if host == "www.thehindu.com":
                return self.answer(200, feed([(0, t) for place, t in news.items() if f"/{place}/" in url.path]), "application/rss+xml")
            if host == "sachet.ndma.gov.in":
                if "FetchXMLFile" in url.path:
                    return self.answer(200, b'<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><info><severity>Extreme</severity></info></alert>', "text/xml")
                return self.answer(200, ndma_page(alert.values()), "text/html;charset=UTF-8")
        self.answer(404, {})

    do_POST = do_GET

    def log_message(self, *_):
        pass


class Control(Outside):
    def do_GET(self):
        with lock:
            self.answer(200, dict(chats=chats, log=log, asked=asked, bank=bank, waiting=len(updates)))

    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with lock:
            for name, store in (("rain", rain), ("alert", alert), ("news", news), ("broken", broken)):
                if name in b:
                    store.clear()
                    store.update(b[name])
            for u in b.get("updates", []):
                numbers["update"] += 1
                updates.append({"update_id": numbers["update"], **u})
            lock.notify_all()
            self.answer(200, dict(last=numbers["update"]))


def no_such_name():
    """Answers every name lookup with "doesn't exist", at once, so the copy can't find anything outside itself."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", 53))
    while True:
        q, who = s.recvfrom(512)
        end = q.index(b"\0", 12) + 5
        s.sendto(q[:2] + b"\x81\x83\0\1\0\0\0\0\0\0" + q[12:end], who)


if __name__ == "__main__":
    threading.Thread(target=no_such_name, daemon=True).start()
    server = ThreadingHTTPServer(("0.0.0.0", 443), Outside)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain("/outside/cert.pem", "/outside/key.pem")
    server.socket = tls.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8099), Control).serve_forever()
