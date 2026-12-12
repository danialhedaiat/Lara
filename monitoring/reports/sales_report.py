"""Daily sales summary sent to a Bale chat.

Runs as the `sales_report` service in monitoring/docker-compose.yml: sleeps until
REPORT_TIME (Tehran) every day and sends the previous day's numbers. Reads only the
grafana_reader views (monitoring/mysql/grafana-views.sql), so no customer data.

Manual use, inside the container:
    python /reports/sales_report.py --print [--date 2026-12-02]   # show, send nothing
    python /reports/sales_report.py --send  [--date 2026-12-02]   # send once now
    python /reports/sales_report.py --chats                       # list chats that wrote to the bot

Settings (environment): MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE,
BALE_TOKEN_FILE, BALE_SALES_CHAT_ID, REPORT_TIME (HH:MM, default 09:00).
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pymysql

TEHRAN = ZoneInfo("Asia/Tehran")
BALE_API = "https://tapi.bale.ai"
# Same list as the Grafana sales dashboard.
PAID = ("wc-processing", "wc-completed", "wc-on-hold", "wc-bslm-completed", "wc-bslm-shipping", "wc-bslm-preparation")
WEEKDAYS = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]
MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

log = logging.getLogger("sales_report")


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = 355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400 + gd + g_d_m[gm - 1]
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        return jy, 1 + days // 31, 1 + days % 31
    return jy, 7 + (days - 186) // 30, 1 + (days - 186) % 30


def fa(value: int | float) -> str:
    return f"{round(value):,}".replace(",", "٬").translate(FA_DIGITS)


def fa_date(day: date) -> str:
    jy, jm, jd = gregorian_to_jalali(day.year, day.month, day.day)
    return f"{WEEKDAYS[day.weekday()]} {fa(jd)} {MONTHS[jm - 1]} {str(jy).translate(FA_DIGITS)}"


def change(now: float, before: float) -> str:
    if not before:
        return ""
    pct = round((now - before) * 100 / before)
    sign = "+" if pct > 0 else "−" if pct < 0 else ""
    return f" ({sign}{fa(abs(pct))}٪)"


def connect() -> pymysql.connections.Connection:
    return pymysql.connect(
        host=os.environ.get("MYSQL_HOST", "mysql"),
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ["MYSQL_DATABASE"],
        charset="utf8mb4",
        connect_timeout=10,
        read_timeout=60,
    )


def day_totals(cur, day: date) -> tuple[int, float]:
    """Paid orders and their total (Toman) on one Tehran calendar day."""
    placeholders = ",".join(["%s"] * len(PAID))
    cur.execute(
        f"SELECT COUNT(*), COALESCE(SUM(total), 0) FROM lara_grafana_orders "
        f"WHERE created_at >= %s AND created_at < %s AND status IN ({placeholders})",
        (day, day + timedelta(days=1), *PAID),
    )
    count, total = cur.fetchone()
    return int(count), float(total)


def build_report(day: date) -> str:
    placeholders = ",".join(["%s"] * len(PAID))
    with connect() as conn, conn.cursor() as cur:
        orders, revenue = day_totals(cur, day)
        week_orders, week_revenue = day_totals(cur, day - timedelta(days=7))
        cur.execute(
            "SELECT COUNT(*) FROM lara_grafana_orders WHERE created_at >= %s AND created_at < %s AND status = 'wc-cancelled'",
            (day, day + timedelta(days=1)),
        )
        cancelled = int(cur.fetchone()[0])
        cur.execute(
            f"SELECT product_name, SUM(qty) AS units FROM lara_grafana_order_lines "
            f"WHERE created_at >= %s AND created_at < %s AND status IN ({placeholders}) "
            f"GROUP BY product_id, product_name ORDER BY units DESC LIMIT 5",
            (day, day + timedelta(days=1), *PAID),
        )
        top = cur.fetchall()

    lines = ["📊 گزارش فروش لارا", fa_date(day), ""]
    lines.append(f"🛒 سفارش‌ها: {fa(orders)}{change(orders, week_orders)}")
    lines.append(f"💰 فروش: {fa(revenue)} تومان{change(revenue, week_revenue)}")
    if orders:
        lines.append(f"🧾 میانگین هر سفارش: {fa(revenue / orders)} تومان")
    lines.append(f"❌ لغوشده: {fa(cancelled)}")
    if week_orders:
        lines.append("")
        lines.append(f"درصدها نسبت به {WEEKDAYS[day.weekday()]} هفته‌ی قبل")
    if top:
        lines += ["", "🏆 پرفروش‌ترین‌ها:"]
        for rank, (name, units) in enumerate(top, 1):
            short = (name or "").split(" | ")[0].strip()
            lines.append(f"{fa(rank)}. {short} — {fa(units)} عدد")
    return "\n".join(lines)


def bale(method: str, payload: dict | None = None) -> dict:
    token = open(os.environ.get("BALE_TOKEN_FILE", "/run/bale_token"), encoding="utf-8").read().strip()
    request = urllib.request.Request(
        f"{BALE_API}/bot{token}/{method}",
        data=json.dumps(payload or {}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        body = json.load(response)
    if not body.get("ok"):
        raise RuntimeError(f"Bale {method} failed: {body.get('description')}")
    return body["result"]


def send(text: str) -> None:
    chat_id = os.environ.get("BALE_SALES_CHAT_ID", "").strip()
    if not chat_id:
        raise RuntimeError("BALE_SALES_CHAT_ID is not set")
    bale("sendMessage", {"chat_id": int(chat_id), "text": text})


def list_chats() -> None:
    seen = {}
    for update in bale("getUpdates"):
        for key in ("message", "channel_post", "my_chat_member"):
            chat = (update.get(key) or {}).get("chat")
            if chat:
                seen[chat["id"]] = chat.get("title") or chat.get("username") or chat.get("first_name") or ""
    if not seen:
        print("No chats yet: add the bot to the group and send any message there, then run again.")
    for chat_id, name in seen.items():
        print(chat_id, name)


def run_forever() -> None:
    report_time = os.environ.get("REPORT_TIME", "09:00")
    hour, minute = (int(x) for x in report_time.split(":"))
    if not os.environ.get("BALE_SALES_CHAT_ID", "").strip():
        log.warning("BALE_SALES_CHAT_ID is empty: not sending reports (see docs/monitoring.md)")
    while True:
        now = datetime.now(TEHRAN)
        target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target <= now:
            target += timedelta(days=1)
        log.info("next report at %s", target.isoformat(timespec="minutes"))
        time.sleep((target - now).total_seconds())
        if not os.environ.get("BALE_SALES_CHAT_ID", "").strip():
            continue
        day = target.date() - timedelta(days=1)
        for attempt in range(1, 4):
            try:
                send(build_report(day))
                log.info("sent report for %s", day)
                break
            except Exception:
                log.exception("report for %s failed (attempt %d of 3)", day, attempt)
                time.sleep(600)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print", action="store_true", help="print the report, send nothing")
    mode.add_argument("--send", action="store_true", help="send the report once now")
    mode.add_argument("--chats", action="store_true", help="list chat ids that wrote to the bot")
    parser.add_argument("--date", type=date.fromisoformat, help="day to report (default: yesterday, Tehran)")
    args = parser.parse_args()
    day = args.date or datetime.now(TEHRAN).date() - timedelta(days=1)
    if args.chats:
        list_chats()
    elif args.print:
        print(build_report(day))
    elif args.send:
        send(build_report(day))
        print("sent")
    else:
        run_forever()


if __name__ == "__main__":
    main()
