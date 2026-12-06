# -*- coding: utf-8 -*-
"""用 GitHub API 提交文件 —— 代理挡掉 github.com:443 时的「push 替代品」。

为什么需要它：2026-11-28 / 12-06 实测本机 `git push` 走代理返回
`CONNECT tunnel failed, response 502`（直连是 `Connection was reset`），
但 `gh api`（api.github.com）一直是通的。于是用 Git Data API 造一个真正的提交：
blob → tree（base_tree 增量）→ commit（单亲）→ 更新 refs/heads/main。

用法：
  python _ghpush.py "提交信息" 文件1 [文件2 ...]     # 路径相对 _gh/
  python _ghpush.py "提交信息" --all                # 把 _gh 里所有改动都提交
  python _ghpush.py "提交信息" 文件1 --dry-run      # 只打印将要做什么

⚠️ 它只追加/更新文件，**不删文件**（删文件请显式在 tree 里给 sha=null，没做）。
⚠️ 本地 git 的 HEAD 不会跟着动 —— 恢复网络后跑
   `git fetch && git reset --hard origin/main` 对齐（本地重复提交会被丢掉）。
"""
import base64, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
GH_DIR = os.path.join(HERE, '_gh')
REPO = 'ProtozoanZZZ/onlyflowers'
BRANCH = 'main'
GH = 'C:/Users/WY/gh-cli/bin/gh.exe'


def run(args, payload=None):
    """跑 gh api；payload 走 --input 临时文件（中文/大文件都安全）。"""
    if payload is not None:
        fd, tmp = tempfile.mkstemp(suffix='.json')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False)
        args = args + ['--input', tmp]
    try:
        r = subprocess.run([GH] + args, capture_output=True, text=True, encoding='utf-8')
    finally:
        if payload is not None:
            os.unlink(tmp)
    if r.returncode != 0:
        raise SystemExit('gh api 失败：' + (r.stderr or r.stdout).strip()[:400])
    out = (r.stdout or '').strip()
    return json.loads(out) if out.startswith(('{', '[')) else out


def gitignore_listed(rel):
    """极简：只挡 .git 目录本身；其余按调用方给的清单来。"""
    return rel.split('/')[0] == '.git'


def walk(d):
    out = []
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x != '.git']
        for f in files:
            p = os.path.join(root, f)
            out.append(os.path.relpath(p, GH_DIR).replace('\\', '/'))
    return sorted(out)


def main():
    argv = sys.argv[1:]
    if not argv:
        raise SystemExit(__doc__)
    msg = argv[0]
    rest = [a for a in argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in argv

    head = run(['api', 'repos/%s/commits/%s' % (REPO, BRANCH)])
    parent = head['sha']
    base_tree = head['commit']['tree']['sha']
    print('远端 HEAD：%s' % parent[:7])

    paths = walk(GH_DIR) if '--all' in argv else rest
    if not paths:
        raise SystemExit('没有要提交的文件')
    print('待提交 %d 个文件' % len(paths))
    if dry:
        for p in paths:
            print('   ' + p)
        return

    entries = []
    for rel in paths:
        p = os.path.join(GH_DIR, rel)
        if not os.path.isfile(p):
            raise SystemExit('文件不存在：' + rel)
        raw = open(p, 'rb').read()
        b = run(['api', '-X', 'POST', 'repos/%s/git/blobs' % REPO],
                {'content': base64.b64encode(raw).decode(), 'encoding': 'base64'})
        entries.append({'path': rel, 'mode': '100644', 'type': 'blob', 'sha': b['sha']})
        print('   blob %s %s (%d B)' % (b['sha'][:7], rel, len(raw)))

    tree = run(['api', '-X', 'POST', 'repos/%s/git/trees' % REPO],
               {'base_tree': base_tree, 'tree': entries})
    commit = run(['api', '-X', 'POST', 'repos/%s/git/commits' % REPO],
                 {'message': msg, 'tree': tree['sha'], 'parents': [parent]})
    run(['api', '-X', 'PATCH', 'repos/%s/git/refs/heads/%s' % (REPO, BRANCH)],
        {'sha': commit['sha'], 'force': False})

    print('✓ 新提交 %s' % commit['sha'][:7])
    print('  https://github.com/%s/commit/%s' % (REPO, commit['sha']))


if __name__ == '__main__':
    main()
