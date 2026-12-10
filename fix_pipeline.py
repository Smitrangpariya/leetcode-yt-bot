"""Run from repository root: python fix_pipeline.py. Backups are stored outside repo."""
from pathlib import Path
import ast, tempfile, shutil
root=Path.cwd()
changes={}
def edit(path, pairs):
    p=root/path
    s=p.read_text(encoding='utf-8')
    for old,new in pairs:
        if old not in s:
            if new in s: continue
            raise SystemExit(f'Unexpected source in {path}: {old[:100]!r}. No files written.')
        s=s.replace(old,new,1)
    ast.parse(s,filename=path)
    changes[p]=s
edit('config.py', [('env("LLM_MODEL", "gemini-2.5-flash")','env("LLM_MODEL", "gemini-3.5-flash-lite")'),('env("PUBLISH_MODE", "manual")','env("PUBLISH_MODE", "auto")')])
edit('pipeline/llm.py', [('    "gemini-3.1-flash-lite",\n    "gemini-3.5-flash-lite",','    "gemini-3.5-flash-lite",\n    "gemini-3.1-flash-lite",'),('MAX_RETRIES = 4','MAX_RETRIES = 4\n_LAST_WORKING = None\n_UNAVAILABLE = set()'),('    preferred = config.LLM_MODEL','    global _LAST_WORKING\n    preferred = _LAST_WORKING or config.LLM_MODEL'),('models = [model for model in models if model]','models = [model for model in models if model and model not in _UNAVAILABLE]'),('                if resp.status_code in (400, 404):','                if resp.status_code == 404:\n                    _UNAVAILABLE.add(model)\n                if resp.status_code in (400, 404):'),('                return parsed','                _LAST_WORKING = model\n                return parsed')])
edit('pipeline/solver.py', [('attempts: int = 3','attempts: int = 5'),('10. Output only the complete JSON object.','10. For in-place problems, Python solution must return the mutated output explicitly. For Sudoku Solver, return the solved 9x9 board, preserve clues, and supply 3 distinct solvable boards, each wrapped as one positional argument.\n11. Python code may use up to 120 lines and Java up to 150. Prefer readable code.\n12. Output only the complete JSON object.'),('sol = verifier.normalize_sol(sol)\n            _validate_tests_against_signatures(sol)','sol = verifier.normalize_sol(sol)\n            sol["problem_id"] = int(problem["id"])\n            _validate_tests_against_signatures(sol)'),('sol = verifier.normalize_sol(sol)\n            _validate_tests_against_signatures(sol)','sol = verifier.normalize_sol(sol)\n            sol["problem_id"] = int(problem["id"])\n            _validate_tests_against_signatures(sol)')])
edit('pipeline/verifier.py', [('if python_lines > 22:', 'if python_lines > 120:'),('max is 22','max is 120'),('if java_lines > 24:', 'if java_lines > 150:'),('max is 24','max is 150'),('code, tests = json.load(sys.stdin)','code, tests, problem_id = json.load(sys.stdin)'),('    result = f(*converted)\n    if hasattr(result, "next"):', '''    result = f(*converted)
    if problem_id == 37:
        board = converted[0] if result is None else result
        digits = set("123456789")
        original = test_args[0]
        if not isinstance(board, list) or len(board) != 9 or any(not isinstance(row, list) or len(row) != 9 for row in board):
            raise ValueError("Sudoku output must be a 9x9 board")
        groups = list(board) + list(zip(*board)) + [[board[r+i][c+j] for i in range(3) for j in range(3)] for r in (0,3,6) for c in (0,3,6)]
        if any(set(group) != digits for group in groups):
            raise ValueError("Sudoku output violates row, column or box rules")
        if any(original[r][c] != "." and original[r][c] != board[r][c] for r in range(9) for c in range(9)):
            raise ValueError("Sudoku output changed a given clue")
        result = board
    if hasattr(result, "next"):'''),('HARNESS, [adapted_code, sol["tests"]]','HARNESS, [adapted_code, sol["tests"], sol.get("problem_id")]')])
# Show a moving window for long code, preserving original line numbers in the sidebar.
edit('pipeline/render.py', [('        D.draw_code(code_panel, code_text, (0, 0, cw, ch), visible=visible, active=active)','''        lines = code_text.splitlines()
        if len(lines) > 20:
            focus = active[0] if active else (visible or len(lines))
            start = max(0, min(focus - 10, len(lines) - 20))
            code_text = "\\n".join(lines[start:start + 20])
            local_visible = max(0, min(20, visible - start)) if visible is not None else None
            local_active = (max(1, active[0] - start), min(20, active[1] - start)) if active else None
            D.draw_code(code_panel, code_text, (0, 0, cw, ch), visible=local_visible, active=local_active)
            ImageDraw.Draw(code_panel).text((12, ch - 28), f"Source lines {start+1}-{min(start+20,len(lines))}", font=D.font(18), fill=D.MUTED)
        else:
            D.draw_code(code_panel, code_text, (0, 0, cw, ch), visible=visible, active=active)''')])
backup=Path(tempfile.mkdtemp(prefix='leetcode-bot-backup-'))
for p,s in changes.items():
    dest=backup/p.relative_to(root); dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,dest)
for p,s in changes.items():
    p.write_text(s,encoding='utf-8'); print('Updated',p.relative_to(root))
print('Original files backed up to',backup)
print('Review git diff before committing. No secrets or workflow files changed.')
