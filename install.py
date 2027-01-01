"""Register skill instructions pointing at this checkout and interpreter."""
import sys
from pathlib import Path
from common import SKILLS

root = Path.home() / ".codex" / "skills"
for name, (description, example) in SKILLS.items():
    target = root / name
    if target.exists():
        print("跳过已有目录", target)
        continue
    script = Path(__file__).resolve().with_name(name.replace("-", "_") + ".py")
    target.mkdir(parents=True)
    guide = f"""---
name: {name}
description: {description}
---

使用当前系统的 shell 调用下列程序，PowerShell 在开头加 &。
"{sys.executable}" -X utf8 "{script}" --help

按需求将 --help 换成具体参数。示例为 {example}。
仅做研究，注明来源和数据日期。日线可能延迟。失败时说明缺失。
只在用户明确要求时写日志或启动循环。禁止接入券商或下单。
"""
    (target / "SKILL.md").write_text(guide, encoding="utf8")
    print("已安装", name)
