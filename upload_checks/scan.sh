#!/bin/bash
# 上传前/后扫描：gitleaks + 路径 + 内容正则。参数：目录 标签
D=$1; L=$2
echo "## $L  $(date -u +%FT%TZ)  dir=$D"
echo "### gitleaks dir"; /tmp/gitleaks/gitleaks dir "$D" --no-banner 2>&1 | tail -2
echo "### 路径扫描（sqlite|db|wal|shm|real_holdings|snapshot|.env|pem|key|credential|secret）"
find "$D" -path "$D/.git" -prune -o -type f -print | grep -Ei '\.(sqlite|sqlite3|db)$|-wal$|-shm$|real_holdings|snapshot|\.env$|\.pem$|id_rsa|\.key$|credential|secret' || echo "无命中"
echo "### 内容正则（令牌/私钥/密钥赋值）"
grep -rInE --exclude-dir=.git 'gh[opsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|(api[_-]?key|secret|passphrase|password)["'"'"' ]*[:=]["'"'"' ]*[A-Za-z0-9/+]{16,}' "$D" || echo "无命中"
echo "### real_holdings 内容出现位置（仅文字提及应为说明性文本）"
grep -rIn --exclude-dir=.git 'real_holdings' "$D" | cut -c1-200 || true
echo "### SQLite 文件头魔数检查"
find "$D" -path "$D/.git" -prune -o -type f -print0 | xargs -0 grep -l "SQLite format 3" 2>/dev/null || echo "无 SQLite 文件"
echo "### 大小"; du -sh --exclude=.git "$D"
