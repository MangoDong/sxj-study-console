#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为项目官网绑定自定义域名。

用法：
    python scripts/set_domain.py study.example.com

会做的事：
  1. 写入 docs/CNAME（GitHub Pages 自定义域名识别文件）
  2. 同步 docs/index.html 里的 canonical / og:url / og:image / twitter 图片地址
  3. 同步 docs/robots.txt、docs/sitemap.xml 与 README.md 里的站点地址
"""
import argparse
import os
import re
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')
ORIGIN_FILE = os.path.join(ROOT, 'scripts', 'site_origin.txt')
DEFAULT_ORIGIN = 'https://mangodong.github.io/sxj-study-console'
DOMAIN_RE = re.compile(r'^(?=.{4,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$')


def main():
    parser = argparse.ArgumentParser(description='绑定自定义域名到 GitHub Pages 静态官网')
    parser.add_argument('domain', help='已解析到 GitHub Pages 的域名，例如 study.example.com')
    parser.add_argument('--dry-run', action='store_true', help='只检查与打印，不写文件')
    args = parser.parse_args()
    domain = args.domain.strip().lower().rstrip('.')
    if '://' in domain or '/' in domain or ':' in domain:
        print('域名格式错误：只填主机名，不要带 https://、端口或路径。例如 study.example.com')
        return 2
    if not DOMAIN_RE.match(domain) or domain.endswith('.github.io'):
        print('域名格式错误或不是自定义域名：' + domain)
        return 2
    old_base = DEFAULT_ORIGIN
    if os.path.exists(ORIGIN_FILE):
        old_base = open(ORIGIN_FILE, encoding='utf-8').read().strip() or DEFAULT_ORIGIN
    new_base = 'https://' + domain
    changed = []
    for rel in ('docs/index.html', 'docs/robots.txt', 'docs/sitemap.xml', 'README.md', 'docs/styles.css', 'docs/app.js'):
        path = os.path.join(ROOT, rel.replace('/', os.sep))
        if not os.path.exists(path):
            continue
        text = open(path, encoding='utf-8').read()
        if old_base in text:
            new_text = text.replace(old_base, new_base)
            changed.append(rel)
            if not args.dry_run:
                open(path, 'w', encoding='utf-8', newline='\n').write(new_text)
    if not args.dry_run:
        with open(os.path.join(DOCS, 'CNAME'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(domain + '\n')
        with open(ORIGIN_FILE, 'w', encoding='utf-8', newline='\n') as f:
            f.write(new_base + '\n')
    print(('【dry-run】' if args.dry_run else '') + '站点地址：%s → %s' % (old_base, new_base))
    print('已更新：' + (', '.join(changed) if changed else '（无引用需要替换）'))
    if not args.dry_run:
        print('已写入 docs/CNAME = ' + domain)
        print('下一步：git add -A && git commit -m "chore: bind custom domain" && git push')
        print('然后到 GitHub 仓库 Settings → Pages → Custom domain 填同一域名，DNS 检查通过后勾选 Enforce HTTPS。')


if __name__ == '__main__':
    sys.exit(main())
