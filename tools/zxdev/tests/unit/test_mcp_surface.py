import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "zxdev"
NEW = {"emu_eval": "eval", "emu_callstack": "callstack", "emu_source_at": "source_at",
       "disasm_range": "disasm_range", "disasm_xrefs": "disasm_xrefs", "disasm_annotate": "disasm_annotate",
       "disasm_export": "disasm_export", "walkthrough_list": "walkthrough_list", "walkthrough_play": "walkthrough"}


def test_new_tools_map_to_session_commands():
    from zxdev.devtools import DevTools
    cmds = DevTools(None).commands()
    text = (SRC / "mcp_server.py").read_text()
    for tool, cmd in NEW.items():
        m = re.search(rf"def {tool}\(.*?\n(?=@server|\Z)", text, re.S)
        assert m, tool
        assert f'_call("{cmd}"' in m.group(0), tool
        assert cmd in cmds, cmd
