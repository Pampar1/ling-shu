"""检查三个页面的编码"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "app" / "static"

files = {
    'chat.html': STATIC / 'chat.html',
    'agent.html': STATIC / 'agent.html',
    'admin_users.html': STATIC / 'admin_users.html',
}

for name, path in files.items():
    content = path.read_text(encoding='utf-8')

    print(f'--- {name} (len={len(content)}) ---')

    keywords = ['灵枢', '用户', '登录', '工单', '管理员', '编辑', '删除']
    for kw in keywords:
        found = content.find(kw)
        if found >= 0:
            context = content[found:found + len(kw) + 10]
            print(f'  OK  "{kw}" -> {repr(context)}')
        else:
            print(f'  BAD "{kw}" NOT FOUND')

    for char in ['å', 'æ', 'ä', 'ç', 'é', 'è', 'ï', 'î', 'ö', 'ü']:
        count = content.count(char)
        if count > 3:
            print(f'  WARN garbled char "{char}" appears {count} times')
    print()
