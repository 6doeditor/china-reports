#!/usr/bin/env bash
# 從 /workspace/china-leadership-reports/ 重新產生靜態站（只保留最新一期中國高層動向）並推送。
# 用法：先把新一期的 .txt 放進該目錄，再執行本腳本。
#   /workspace/china-reports-site/publish.sh
# 來源 .txt 不會被修改或刪除。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

python3 "$ROOT/build.py"

if [ ! -d .git ]; then
  echo "錯誤：${ROOT} 還不是 git 倉庫，無法推送。" >&2
  exit 1
fi

git add -A -- .

if git diff --cached --quiet; then
  echo "沒有變更，不必提交。網站已是最新。"
  exit 0
fi

msg="更新中國報告入口：$(date '+%Y-%m-%d %H:%M %Z')"
git commit -m "$msg"
git push origin HEAD
echo "已推送。公開網址：https://6doeditor.github.io/china-reports/"
