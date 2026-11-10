#!/usr/bin/env python3
"""为三个归档分支生成 verification/、MANIFEST.md、FILE_LIST.txt、EXCLUSIONS.md、ARCHIVE_SHA256SUMS（不改动任何来源文件）"""
import hashlib, os, subprocess, shutil, datetime, filecmp
from zoneinfo import ZoneInfo
U='/workspace/phase3_6/github_upload'; ST=U+'/stage'; BASE='3a079d763d615437fdaaafcdf9956a1feaa3f8ef'
REPO='git@github.com:Zwuji5588-ctrl/quant-desk-morning-review2-20261110 (private)'
def sha(p):
    h=hashlib.sha256(); f=open(p,'rb')
    for c in iter(lambda:f.read(1<<20),b''): h.update(c)
    return h.hexdigest()
def run(c,cwd=None): return subprocess.run(c,shell=True,cwd=cwd,capture_output=True,text=True)
ZIP3='/workspace/phase3_pack/phase3_acceptance_pack.zip'; ZIP36='/workspace/phase3_6/pack/phase3_6_pack_20261110.zip'
SRC={'b1':[('sprint/morning-20261110-phase3-acceptance','3b715fe7f9f3c1939c38b0c9a75fef2151188fd9','source_branch_export')],
     'b2':[('sprint/phase4-forward-sim-prep','6ca412546f2981203323d6e367927a91dc122859','source_branch_export_phase4')],
     'b3':[('sprint/phase5-strategy-review','2d4c19d5dd8895a3173df8a23b713db695516e1f','phase5/source_branch_export'),
           ('sprint/phase6-live-readiness','14b86f61a379ce206af84d82b2e2f6b445cbd230','phase6/source_branch_export')]}
NAME={'b1':'archive/phase3-acceptance-20261110','b2':'archive/phase4-forward-sim-prep-20261110','b3':'archive/phase5-phase6-deliverables-20261110'}
PACKDIR={'b1':'phase3_pack','b2':'phase3_6_pack_20261110','b3':'phase3_6_pack_20261110'}
PACK_ZIP={'b1':ZIP3,'b2':ZIP36,'b3':ZIP36}
# 确认 tip 与本地分支一致
for b in SRC:
    for br,tip,_ in SRC[b]:
        assert run(f'git -C /workspace/quant-desk rev-parse refs/heads/{br}').stdout.strip()==tip,(br,tip)
for b in ['b1','b2','b3']:
    R=f'{ST}/{b}'; V=R+'/verification'; os.makedirs(V,exist_ok=True)
    pk=f'{R}/{PACKDIR[b]}'
    # 1) 原始 ZIP sha256（ZIP 本身不上传）
    zs=sha(PACK_ZIP[b])
    open(V+'/original_zip_sha256.txt','w').write(f'{zs}  {os.path.basename(PACK_ZIP[b])}\n# 本地路径: {PACK_ZIP[b]}（未改动、未上传；内容已完整解压到 {PACKDIR[b]}/ 或其本分支子集）\n# 外层 ZIP 内的 sha256 文件：' + '原 ZIP 旁的 .sha256 文件副本一并附在本目录\n')
    side=PACK_ZIP[b]+'.sha256'
    if os.path.exists(side): shutil.copy(side, V+'/'+os.path.basename(side))
    # 2) 解压后逐文件核验（包内原始 SHA256SUMS）
    lines=[l for l in open(pk+'/SHA256SUMS').read().splitlines() if l.strip()]
    ok=fail=absent=0; out=[]; absent_list=[]
    for l in lines:
        h,p=l.split(None,1); p=p.lstrip('*'); fp=os.path.join(pk,p)
        if not os.path.exists(fp): absent+=1; absent_list.append(p); out.append(f'ABSENT_ON_THIS_BRANCH {p}'); continue
        if sha(fp)==h: ok+=1; out.append(f'OK {p}')
        else: fail+=1; out.append(f'FAIL {p}')
    other={'b2':'archive/phase5-phase6-deliverables-20261110','b3':'archive/phase4-forward-sim-prep-20261110'}.get(b)
    hdr=f'# 解压后逐文件核验：{PACKDIR[b]}/SHA256SUMS（ZIP 内原件）\n# 条目 {len(lines)}；OK {ok}；FAIL {fail}；本分支缺省 {absent}\n'
    if absent: hdr+=f'# 缺省条目全部在分支 {other} 上（按阶段拆分，非遗漏），见下方 ABSENT_ON_THIS_BRANCH 行\n'
    open(V+'/post_extraction_verify.txt','w').write(hdr+'\n'.join(out)+'\n')
    # pack 内文件中未列入原 SHA256SUMS 的（SHA256SUMS 自身）
    listed={l.split(None,1)[1].lstrip('*') for l in lines}
    unl=[os.path.relpath(os.path.join(d,f),pk) for d,_,fs in os.walk(pk) for f in fs if os.path.relpath(os.path.join(d,f),pk) not in listed]
    with open(V+'/post_extraction_verify.txt','a') as f: f.write('# 包内未被原 SHA256SUMS 覆盖的文件（由外层 ZIP sha256 覆盖）：'+', '.join(sorted(unl))+'\n')
    # 3) 来源导出 vs 包内副本比较
    cmp=[]
    for br,tip,ex in SRC[b]:
        ef=f'{R}/{ex}/files'
        if b=='b1': pf=pk+'/05_code_and_tests'
        else: pf=pk+'/'+('phase4' if 'phase4' in br else 'phase5' if 'phase5' in br else 'phase6')+'/files'
        same=diff=only_e=0; det=[]
        for d,_,fs in os.walk(ef):
            for f in fs:
                rel=os.path.relpath(os.path.join(d,f),ef); q=os.path.join(pf,rel)
                if b=='b1' and not os.path.exists(q):
                    if rel.startswith('reports/phase3/evidence/'): q=pk+'/04_evidence/'+os.path.basename(rel)
                    elif rel.startswith('reports/phase3/'): q=pk+'/03_reports/'+os.path.basename(rel)
                if not os.path.exists(q): only_e+=1; det.append(f'ONLY_IN_GIT_ARCHIVE_EXPORT {rel}')
                elif sha(q)==sha(os.path.join(d,f)): same+=1
                else: diff+=1; det.append(f'DIFFERENT {rel}')
        only_p=[os.path.relpath(os.path.join(d,f),pf) for d,_,fs in os.walk(pf) for f in fs if not os.path.exists(os.path.join(ef,os.path.relpath(os.path.join(d,f),pf)))]
        cmp.append(f'## {br} @ {tip}\ngit archive 导出: {ex}/files  vs 包内副本: {os.path.relpath(pf,R)}{'（reports/phase3/evidence/* 对照 04_evidence/，reports/phase3/*.md 对照 03_reports/）' if b=='b1' else ''}\n相同 {same}；不同 {diff}；仅在导出中 {only_e}；仅在包内副本 {len(only_p)}\n'+'\n'.join(det+[f'ONLY_IN_PACK_COPY {x}' for x in sorted(only_p)])+'\n')
    open(V+'/source_export_vs_pack_copy.txt','w').write('\n'.join(cmp))
    # 4) 扫描记录
    os.makedirs(V+'/bundle_object_scans',exist_ok=True)
    for f in os.listdir(U+'/scan_bundles'):
        if f.startswith(b+'__'): shutil.copy(U+'/scan_bundles/'+f, V+'/bundle_object_scans/'+f[4:])
    shutil.copy(U+f'/scan_pre/{b}.txt', V+'/pre_upload_sensitive_scan.txt')
    # 5) MANIFEST
    srcrows='\n'.join(f'| `{NAME[b]}` | `{br}` | `{tip}` | `{ex}/` |' for br,tip,ex in SRC[b])
    bundles=[os.path.relpath(os.path.join(d,f),R) for d,_,fs in os.walk(R) for f in fs if f.endswith('.bundle')]
    man=f'''# MANIFEST — {NAME[b]}

仓库：{REPO}
生成时间：{datetime.datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d %H:%M')}（Asia/Shanghai，UTC+8）
性质：**仅归档**。不是修复、验收或上线授权；HOLD 未解除；未合并任何分支；未启动正式 Builder / 前瞻模拟；无真实交易。

## 1. 归档提交 → 来源分支 → 来源 tip（完整 SHA）

| 归档分支 | 来源分支（本地 /workspace/quant-desk） | 来源 tip 完整 SHA | 本分支内的导出目录 |
|---|---|---|---|
{srcrows}

基点（base）：`{BASE}`（3a079d7）。

## 2. 为什么远程 HEAD 与来源 tip 不同

本分支是 **orphan 分支，只含文件，不含 sprint 分支的 git 历史**。来源分支的本地历史未改写，其更早的提交里仍有 `real_holdings/snapshot.json` 和嵌套归档，因此出于安全没有推送任何来源提交；远程 HEAD 是一个新的归档提交，其 SHA 必然不同于来源 tip。

## 3. 如何核验来源 tip

1. 增量 bundle（{BASE[:7]}..tip，前置条件为基点 3a079d7）：
''' + '\n'.join(f'   - `{x}`' for x in sorted(bundles)) + f'''
   `git bundle list-heads <bundle>` 输出即来源 tip；本分支已附输出：`*/bundle_verify.txt`、`verification/bundle_object_scans/*.txt`。
2. 补丁：`*/patches/*.patch`（git format-patch {BASE[:7]}..tip），在 3a079d7 上依次 `git am` 后的 HEAD 树应与 tip 树一致；提交链见 `*/commit_chain.txt`、`*/commit_log_full.txt`。
3. 改动文件原文：`*/files/`（`git archive <tip>` 导出 A/M 文件），与包内副本的逐文件比对见 `verification/source_export_vs_pack_copy.txt`。

## 4. 内容

- `{PACKDIR[b]}/`：交付包 ZIP 完整解压（原目录结构）{'' if b=='b1' else '中属于本分支的子集 + 共享部分（00_plan、01_formal_readonly_recheck、03_security_scan、README.md、原 SHA256SUMS、02_git/bundle_verify.txt）'}。
- 来源导出目录（见第 1 节）：files/、patches/、commit_chain.txt、commit_log_full.txt、diffstat_vs_base.txt、name_status_vs_base.txt、changed_files.txt、增量 bundle、bundle_verify.txt、SOURCE.txt。
- `plans/phase3-phase6/`：总计划 PHASE3_6_MASTER_PLAN.md、TASK_BOARD、EVIDENCE_INDEX、两份任务书原文（三个归档分支上都有同一份）。
- `verification/`：原 ZIP sha256、解压后逐文件核验、导出与包内副本比对、bundle 对象扫描、上传前敏感扫描。
- `ARCHIVE_SHA256SUMS`：本提交全部文件（除自身）的 sha256；`FILE_LIST.txt`：文件清单；`EXCLUSIONS.md`：未上传内容及原因。
- `upload_reports/`（后续第二个提交加入）：分支上传报告、总报告、推送后 fresh clone 核验与扫描记录。

## 5. 校验数据

- 原 ZIP：`{os.path.basename(PACK_ZIP[b])}` sha256 `{zs}`
- 解压后逐文件核验：条目 {len(lines)}，OK {ok}，FAIL {fail}，本分支缺省 {absent}{('（全部在 '+other+'）') if absent else ''}
'''
    open(R+'/MANIFEST.md','w').write(man)
    excl=f'''# EXCLUSIONS — {NAME[b]}

以下内容**有意未上传**，逐项说明原因（无静默遗漏）。

| 项目 | 原因 | 替代/核验方式 |
|---|---|---|
| 来源 sprint 分支的 git 历史（所有提交对象） | 本地历史未改写，早期提交含 real_holdings/snapshot.json 与嵌套归档 | 远程为 orphan 文件快照；tip 通过 bundle list-heads + 补丁核验 |
| 原始交付包 ZIP 文件本身（{os.path.basename(PACK_ZIP[b])}） | 内容已完整解压上传；避免嵌套归档/重复二进制；原件不得改动 | `verification/original_zip_sha256.txt` 记录 sha256 |
| real_holdings/（目录与 snapshot.json） | 真实账户敏感快照，安全要求禁止 | 不在任何包或导出中；bundle 对象扫描确认无 real_holdings 路径的 blob/tree 对象（仅根树条目名引用，内容对象不在 bundle 内） |
| db/desk.sqlite 及 -wal/-shm、任何 .sqlite/.db | 正式数据库，禁止上传 | 只上传 mode=ro 复核的计数与 sha256 文本 |
| 私钥/助记词/API Secret/验证码/账户凭证 | 禁止；本项目从未获取 | gitleaks + 正则扫描 0 真实命中 |
'''
    if b!='b1':
        excl+=f'| 交付包中另一分支的阶段目录与 bundle（见 verification/post_extraction_verify.txt 的 ABSENT_ON_THIS_BRANCH 行） | 按用户要求三分支拆分 | 已上传到 `{other}` |\n'
    excl+='''
## 已上传但需说明的文件（经人工判断保留）

- `*/wp37_desk_readonly_detail_1.txt`（若在本分支）：正式 desk.sqlite 的 mode=ro 表行计数，含一行 `real_holdings: 5`，**只是行数，无任何持仓内容**；保留以支持正式只读复核证据。
- 扫描命中的 `助记词/私钥/密钥/验证码/密码/passphrase/api-secret/mnemonic/real_holdings` 均为：禁令文本、runbook/检查清单条目、真实交易阻断守卫中的环境变量名/HTTP 头名正则（src/live/real_trade_guard.py）、sparse-checkout 排除 real_holdings 的脚本与日志。逐条见 verification/pre_upload_sensitive_scan.txt。
- `03_security_scan/secret_scan.txt` 的路径名含 secret：是扫描报告本身，不是密钥。

## 不确定而排除的文件

无。所有候选文件都已判定为可上传或明确排除（上表）。
'''
    open(R+'/EXCLUSIONS.md','w').write(excl)
    # 6) FILE_LIST + ARCHIVE_SHA256SUMS
    files=sorted(os.path.relpath(os.path.join(d,f),R) for d,ds,fs in os.walk(R) for f in fs if '.git' not in d.split(os.sep))
    files=[f for f in files if f not in ('ARCHIVE_SHA256SUMS','FILE_LIST.txt')]
    open(R+'/FILE_LIST.txt','w').write(f'# {NAME[b]} 文件清单（不含 FILE_LIST.txt 与 ARCHIVE_SHA256SUMS 自身；upload_reports/ 在第二个提交加入）\n# 文件数 {len(files)}\n'+'\n'.join(f'{os.path.getsize(os.path.join(R,f))}\t{f}' for f in files)+'\n')
    files.append('FILE_LIST.txt')
    open(R+'/ARCHIVE_SHA256SUMS','w').write(''.join(f'{sha(os.path.join(R,f))}  {f}\n' for f in sorted(files)))
    print(b, NAME[b], 'files', len(files)+1, 'zip', zs[:12], 'verify ok/fail/absent', ok, fail, absent)
