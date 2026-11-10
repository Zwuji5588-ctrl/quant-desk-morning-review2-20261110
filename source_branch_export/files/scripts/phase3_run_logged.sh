#!/bin/bash
# usage: run_logged.sh OUTFILE LABEL CWD -- cmd...
out=$1; label=$2; cwd=$3; shift 4
s=$(date -u +%FT%T.%3NZ); s_ns=$(date +%s%N)
{ echo "### $label"; echo "### 命令: $*"; echo "### 工作目录: $cwd"; echo "### 环境: PYTHONDONTWRITEBYTECODE=1 ${GIT_DIR:+GIT_DIR=$GIT_DIR}"; echo "### 开始(UTC): $s"; echo "### ---- 原始输出（未过滤）----"; } > "$out"
( cd "$cwd" && PYTHONDONTWRITEBYTECODE=1 "$@" ) >> "$out" 2>&1; rc=$?
e=$(date -u +%FT%T.%3NZ); e_ns=$(date +%s%N)
{ echo "### ---- 结束 ----"; echo "### 结束(UTC): $e"; echo "### 时长(秒): $(awk "BEGIN{printf \"%.2f\", ($e_ns-$s_ns)/1e9}")"; echo "### 退出码: $rc"; } >> "$out"
exit 0
