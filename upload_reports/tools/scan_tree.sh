#!/bin/bash
# 用法: scan_tree.sh <dir> <outfile>   —— gitleaks + 路径 + 正则（含中文）扫描
D=$1; O=$2; : > $O
echo "== 目录: $D  文件数: $(find $D -type f -not -path '*/.git/*' | wc -l)" >> $O
echo "== [1] gitleaks dir" >> $O; /tmp/gitleaks/gitleaks dir $D --no-banner --redact >> $O 2>&1; echo "gitleaks rc=$?" >> $O
echo "== [2] 路径扫描" >> $O
find $D -not -path '*/.git/*' -type f | sed "s#^$D/##" | grep -Ei 'real_holdings|\.sqlite[0-9]*$|\.db$|-wal$|-shm$|\.pem$|\.key$|\.p12$|\.pfx$|id_rsa|id_ed25519|(^|/)\.env|snapshot\.json|\.zip$|credential|secret|wallet|keystore' >> $O && true
echo "(路径扫描结束)" >> $O
echo "== [3] 正则扫描（文件:行号:命中片段，截断120字符）" >> $O
grep -rnIEo --exclude-dir=.git '.{0,40}(-----BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|api[_-]?secret|secret[_-]?key|passphrase|password\s*[=:]|mnemonic|seed phrase|助记词|私钥|密钥|验证码|密码|口令|真实持仓|身份证|银行卡|real_holdings).{0,40}' $D | cut -c1-200 >> $O
echo "== [4] 正则命中按关键词统计" >> $O
for k in 'PRIVATE KEY' 'ghp_' 'gho_' 'github_pat_' 'sk-[A-Za-z0-9]{20,}' 'AKIA' 'xox' 'api[_-]?secret' 'secret[_-]?key' 'passphrase' 'password\s*[=:]' 'mnemonic' 'seed phrase' '助记词' '私钥' '密钥' '验证码' '密码' '口令' '真实持仓' '身份证' '银行卡' 'real_holdings'; do
  c=$(grep -rIlE --exclude-dir=.git "$k" $D | wc -l); echo "$k: 命中文件数 $c" >> $O; done
