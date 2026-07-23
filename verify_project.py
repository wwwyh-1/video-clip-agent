import os
from pathlib import Path
agent_dir = Path(__file__).resolve().parent / "aipy_agent"
files = [
    "manifest.json",
    "server.js", 
    "index.html",
    "icon.svg",
    "package.json"
]
print("=" * 60)
print("📋 视频剪辑智能体 - 项目文件验证")
print("=" * 60)
all_ok = True
for f in files:
    fp = agent_dir / f
    exists = fp.exists()
    if exists:
        size = fp.stat().st_size
        print(f"  ✅ {f} ({size:,} bytes)")
    else:
        print(f"  ❌ {f} - 文件不存在!")
        all_ok = False
print()
if all_ok:
    print("🎉 所有文件创建成功！项目结构完整！")
    print(f"\n📂 项目路径: {agent_dir}")
    print(f"📄 文件列表:")
    for f in files:
        print(f"     - {f}")
else:
    print("⚠️ 部分文件缺失，请检查")
    
utils.set_state(success=all_ok, agent_dir=str(agent_dir))