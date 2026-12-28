"""判定這次抓取的 data/latest.json 能不能發布。

原本這段判斷寫在 update.yml 裡，抽成檔案是為了能測。
exit code：0＝可以發布；1＝異常，保留上一版並報錯；
          2＝來源在公告的停機時段內，保留上一版但不算失敗（不寄信）。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

# 41 張卡，穩定狀態綠燈 39（MI 月度通膨預期在 Actions 的 IP 上必然 403）。
# 門檻 30：容得下 ABS 以外任一來源整個掛掉，但擋得住 ABS 26 張整批掛掉。
# **接新卡或刪卡後必須跟著重算。**
MIN_GREEN = 30
# ABS 停機時只剩 15 張非 ABS 卡，平常綠 10～13。低於 8 代表別的來源也壞了，照樣要報錯。
MIN_GREEN_WITHOUT_ABS = 8

OK, FAIL, HOLD = 0, 1, 2


def decide(latest: dict, outages: dict, now: datetime) -> tuple[int, str]:
    green = latest["summary"]["green"]
    if green >= MIN_GREEN:
        return OK, f"綠燈 {green} 張，可以發布"

    if "ABS" not in latest.get("source_outage", []):
        return FAIL, f"綠燈只有 {green} 張（門檻 {MIN_GREEN}），判定抓取異常，中止更新以保留上一版資料"

    planned = next((w for w in outages.get("ABS", [])
                    if datetime.fromisoformat(w["from"]) <= now < datetime.fromisoformat(w["until"])),
                   None)
    if planned and green >= MIN_GREEN_WITHOUT_ABS:
        return HOLD, f"ABS 在公告停機時段內，保留上一版資料、不算失敗。{planned['note']}"
    if planned:
        return FAIL, f"ABS 在公告停機時段內，但其他來源綠燈也只有 {green} 張，請查別的來源"
    return FAIL, ("ABS Data API 暫停服務（伺服器回 5xx），屬來源端問題、不是程式錯誤。"
                  "已保留上一版資料，ABS 恢復後下一次排程會自動補上")


def main() -> int:
    latest = json.loads((DATA / "latest.json").read_text(encoding="utf-8"))
    outages = json.loads((DATA / "planned_outages.json").read_text(encoding="utf-8"))
    s = latest["summary"]
    print(f"綠燈 {s['green']} / 黃燈 {s['yellow']} / 未取得 {s['gray']}（共 {sum(s.values())}）")
    code, msg = decide(latest, outages, datetime.now(timezone.utc))
    print({OK: "", FAIL: "::error::", HOLD: "::notice::"}[code] + msg)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
