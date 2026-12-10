#!/usr/bin/env bash
# 重放全部五步：上游基线、最初预测、故障（补丁前）、修复（补丁后）、回归。
# 用法：bash scripts/replay.sh [工作目录]   （默认 ./_replay）
# 需要：git、Node.js >= 22.19（自带 npm）、能访问 github.com 和 npm registry。
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
WORK="${1:-$HERE/_replay}"
PIN=faac585884ae2c013a6b1400f3e9e77f10b34bac
TEST=test/course/tool-failure-observer.test.ts
mkdir -p "$WORK" && cd "$WORK"
if [ ! -d pi ]; then
  git clone --depth 1 --branch v1.6.0 https://github.com/earendil-works/pi.git || exit 1
fi
cd pi
[ "$(git rev-parse HEAD)" = "$PIN" ] || { git checkout -q "$PIN" || exit 1; }
git checkout -q -- . && git clean -fdq packages/agent/test/course
[ -d node_modules ] || npm ci --ignore-scripts || exit 1
OUT="$WORK/out"; mkdir -p "$OUT"
run() { # name, trace dir, test args...
  local name="$1" trace="$2"; shift 2
  PI_COURSE_TRACE_DIR="$trace" npm test --workspace "@earendil-works/pi-agent-core" -- "$@" > "$OUT/$name.log" 2>&1
  echo "[$name] exit=$? -> $OUT/$name.log"; grep -E "Tests +[0-9]" "$OUT/$name.log"
}
echo "== 0 上游既有基线用例（未打任何补丁）"
run 0-upstream-baseline "" test/agent-loop.test.ts -t "should prepare tool arguments for validation"
echo "== 1 打上补丁 0001：夹具、测试、观测器 v1，断言按最初预测写（预期：5 项失败，其中 2 项是预测错误）"
git apply "$HERE"/patch/0001-*.patch || exit 1
run 1-first-predictions "$OUT/first-predictions" "$TEST"
echo "== 2 打上补丁 0002：修正两处预测（预期：4 项失败，都是观测器漏记）"
git apply "$HERE"/patch/0002-*.patch || exit 1
run 2-before-patch "$OUT/before-patch" "$TEST"
echo "== 3 打上最小补丁（预期：9 项全部通过）"
git apply "$HERE"/patch/0003-*.patch || exit 1
run 3-after-patch "$OUT/after-patch" "$TEST"
echo "== 4 回归：上游 agent-loop 用例 + 本作业用例（预期：50 项通过）"
run 4-regression "" test/agent-loop.test.ts test/agent-tool-typebox.test.ts test/course
echo "== 轨迹文件哈希（应与 trace/SHA256SUMS 里 before-patch、after-patch 的条目一致）"
(cd "$OUT" && sha256sum before-patch/*.json after-patch/*.json)
