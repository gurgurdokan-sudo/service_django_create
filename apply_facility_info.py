"""施設紹介ページの公開前確認中項目を実情報に差し替える。

- frontend/src/data/facilityData.js の OFFICE_INFO
- dashboard/views/home.py の public_site_data
- frontend/vite.config.js に base を追加（画像404対策）
使い方: リポジトリのルートで python3 apply_facility_info.py
"""
import re
import shutil
import sys
from pathlib import Path

root = Path.cwd()
targets = {
    "facility": root / "frontend/src/data/facilityData.js",
    "home": root / "dashboard/views/home.py",
    "vite": root / "frontend/vite.config.js",
}
for p in targets.values():
    if not p.exists():
        sys.exit(f"{p} が見つかりません。リポジトリのルートで実行してください。")
    shutil.copy(p, p.with_suffix(p.suffix + ".bak"))

# --- facilityData.js ---
t = targets["facility"].read_text()
replacements = {
    "serviceType": "地域密着型通所介護",
    "postalCode": "XXX-XXXX",
    "address": "埼玉県新座市XX",
    "phone": "048-***-****",
    "phoneHours": "月〜土曜 9:00〜18:00",
    "businessDays": "月〜土曜",
    "businessHours": "9:00〜18:00（延長可）",
    "holidays": "日曜定休（年末年始・夏期休暇・祝日等は休みあり）",
    "access": "西武池袋線 XX駅よりバス「XX」下車、徒歩XX分",
}
for key, value in replacements.items():
    t, n = re.subn(rf"({key}:\s*)'[^']*'", rf"\g<1>'{value}'", t, count=1)
    print(f"facilityData {key}: {n}件")
if "株式会社うんえい" not in t:
    t = t.replace(
        "export const OFFICE_INFO = {",
        "// コメントコメント\n"
        "export const OFFICE_INFO = {",
        1,
    )
targets["facility"].write_text(t)

# --- home.py ---
t = targets["home"].read_text()
home_replacements = {
    "businessDays": "月〜土曜",
    "businessHours": "9:00〜18:00（延長可）",
    "holidays": "日曜定休（年末年始・夏期休暇・祝日等は休みあり）",
}
for key, value in home_replacements.items():
    t, n = re.subn(rf'("{key}":\s*)"[^"]*"', rf'\g<1>"{value}"', t, count=1)
    print(f"home.py {key}: {n}件")
targets["home"].write_text(t)

# --- vite.config.js ---
t = targets["vite"].read_text()
if "base:" not in t:
    t = t.replace(
        "export default defineConfig({",
        "export default defineConfig({\n  base: '/static/public-home/',",
        1,
    )
    targets["vite"].write_text(t)
    print("vite base: 追加")
else:
    print("vite base: 設定済み")

print("次に: cd frontend && npm run build して生成物を static/public-home/ へ配置")