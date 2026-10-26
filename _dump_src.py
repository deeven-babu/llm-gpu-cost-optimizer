import pathlib

base = pathlib.Path(__file__).parent

db_text = (base / "utils" / "database.py").read_text(encoding="utf-8")
(base / "_db_dump.txt").write_text(db_text, encoding="ascii")

app_lines = (base / "app.py").read_text(encoding="utf-8").split("\n")
app_optimize = "\n".join(app_lines[155:1165])
(base / "_app_optimize.txt").write_text(app_optimize, encoding="ascii")

print("db_dump bytes:", (base / "_db_dump.txt").stat().st_size)
print("app_optimize bytes:", (base / "_app_optimize.txt").stat().st_size)
print("DONE")
