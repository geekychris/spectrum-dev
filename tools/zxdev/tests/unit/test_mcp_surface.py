import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "zxdev"
NEW = {"emu_eval": "eval", "emu_callstack": "callstack", "emu_source_at": "source_at",
       "disasm_range": "disasm_range", "disasm_xrefs": "disasm_xrefs", "disasm_annotate": "disasm_annotate",
       "disasm_export": "disasm_export", "walkthrough_list": "walkthrough_list", "walkthrough_play": "walkthrough",
       "emu_step_out": "step_out", "emu_step_line": "step_line", "emu_run_to_addr": "run_to_addr",
       "emu_break_line": "break_line", "emu_break_if": "break_if", "emu_watch_ex": "watch_ex",
       "emu_watch_expr": "watch_expr", "emu_debug_state": "debug_state", "emu_resume_debug": "dbg_resume",
       "emu_hw_inspect": "hw_inspect", "emu_rewind_enable": "rewind_enable", "emu_rewind": "rewind",
       "emu_rewind_status": "rewind_status", "disasm_coverage": "coverage"}


def test_new_tools_map_to_session_commands():
    from zxdev.devtools import DevTools
    cmds = DevTools(None).commands()
    text = (SRC / "mcp_server.py").read_text()
    for tool, cmd in NEW.items():
        m = re.search(rf"def {tool}\(.*?\n(?=@server|\Z)", text, re.S)
        assert m, tool
        assert f'_call("{cmd}"' in m.group(0), tool
        assert cmd in cmds, cmd
