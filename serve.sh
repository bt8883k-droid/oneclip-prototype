#!/usr/bin/env bash
# OneClip 프로토타입 v0.2 — 로컬 전용 실행 (외부 유료 API 호출 없음, SQLite 기반)
set -euo pipefail
cd "$(dirname "$0")"
export PORT="${1:-5060}"
if [ ! -f data/oneclip.db ]; then
  python3 seed.py
fi
echo "OneClip Prototype v0.2 (local only) -> http://127.0.0.1:${PORT}"
echo "  참여자(모바일): http://127.0.0.1:${PORT}/team/chungbaji"
echo "  담당자(PC)    : http://127.0.0.1:${PORT}/admin"
echo "  ※ Chrome은 5060(SIP) 포트를 차단합니다. Chrome 탭에서 ERR_UNSAFE_PORT가 뜨면 ./serve.sh 5080 으로 실행하세요."
echo "종료: Ctrl+C"
exec python3 server.py
