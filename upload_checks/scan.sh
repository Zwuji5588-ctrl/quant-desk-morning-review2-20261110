#!/bin/bash
# DEF-H3 安全扫描：gitleaks（目录，可选 git 提交范围）+ 敏感路径 + 内容正则 + SQLite 文件头（按前 16 字节判断）+ 入口代码绕过/网络检查。
# 用法：h3_security_scan.sh DIR LABEL [GIT_REPO_DIR LOG_RANGE]
D=$1; L=$2; R=${3:-}; RANGE=${4:-}
GL=/tmp/gitleaks/gitleaks
echo "## $L  $(date -u +%FT%TZ)  dir=$D  gitleaks=$($GL version 2>/dev/null)"
echo "### gitleaks dir"; $GL dir "$D" --no-banner 2>&1 | tail -n 2; echo "gitleaks dir exit=${PIPESTATUS[0]}"
if [ -n "$R" ]; then echo "### gitleaks git $RANGE"; $GL git "$R" --log-opts="$RANGE" --no-banner 2>&1 | tail -n 2; echo "gitleaks git exit=${PIPESTATUS[0]}"; fi
echo "### 敏感路径（sqlite|db|wal|shm|real_holdings|snapshot|.env|pem|key|credential|secret）"
find "$D" -path "$D/.git" -prune -o -type f -print | grep -Ei '\.(sqlite|sqlite3|db)$|-wal$|-shm$|real_holdings|snapshot|\.env$|\.pem$|id_rsa|\.key$|credential|secret' || echo "无命中"
echo "### 内容正则（令牌 / 私钥 / 密钥赋值 / 助记词字样）"
grep -rInE --exclude-dir=.git 'gh[opsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(api[_-]?key|secret|passphrase|password|mnemonic|seed_phrase)["'"'"' ]*[:=]["'"'"' ]*[A-Za-z0-9/+]{16,}' "$D" || echo "无命中"
echo "### SQLite 文件（按文件头 'SQLite format 3\\0' 判断）"
n=0; while IFS= read -r -d '' f; do if [ "$(head -c 15 "$f" 2>/dev/null)" = "SQLite format 3" ]; then echo "SQLITE: $f"; n=$((n+1)); fi; done < <(find "$D" -path "$D/.git" -prune -o -type f -print0); [ $n = 0 ] && echo "无 SQLite 文件"
echo "### real_holdings 文字出现位置（应只是说明性文本）"
grep -rIl --exclude-dir=.git 'real_holdings' "$D" | sed "s#^$D/##" || echo "无"
G=$(find "$D" -path "$D/.git" -prune -o -type f -name run_builder_gated.py -print | head -1)
if [ -n "$G" ]; then
 echo "### 入口代码检查: $G"
 echo "绕过开关 / argv: $(grep -cE -- '--force|ignore[-_]hold|skip[-_]chain|argparse|sys\.argv' "$G") 处"
 echo "网络/子进程模块: $(grep -cE '^\s*(import|from)\s+(requests|urllib|http|socket|subprocess)' "$G") 处"
 echo "hold_state 返回 RELEASED 的语句: $(awk '/^def hold_state/,/^def classify/' "$G" | grep -c 'return "RELEASED"') 处"
fi
echo "### 大小"; du -sh --exclude=.git "$D"
