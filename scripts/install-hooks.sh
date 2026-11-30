#!/bin/sh
# 把 pre-push 装进 .git/hooks
cp scripts/pre-push .git/hooks/pre-push
chmod +x .git/hooks/pre-push
echo "已安装 pre-push 钩子"
