"""What the book says about the code is read from the code: facts.py OUT EDITION writes OUT/facts.tex and the excerpts.
A name that is not in the code any more stops the book: then the text needs a look too."""
import ast
import os
import re
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, EDITION = sys.argv[1:]


def read(name):
    with open(f"{HERE}/../{name}", encoding="utf-8") as f:
        return f.read()


def write(name, text):
    with open(f"{OUT}/{name}", "w", encoding="utf-8") as f:
        f.write(text)


def python(name, function):
    """A function as it stands in the file, without its indentation."""
    text = read(name)
    found = [n for n in ast.walk(ast.parse(text))
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == function]
    if len(found) != 1:
        sys.exit(f"{name}: {len(found)} functions {function}")
    lines = text.split("\n")[found[0].lineno - 1:found[0].end_lineno]
    return "\n".join(line[found[0].col_offset:] for line in lines) + "\n"


def between(name, first, last):
    """The lines from the one that begins with first to the next one that begins with last."""
    text = read(name)
    start = text.find("\n" + first) + 1
    if not start or text.count("\n" + first) != 1:
        sys.exit(f"{name}: not once: {first}")
    end = text.index("\n" + last, start) + 1 + len(last)
    return textwrap.dedent(text[start:end].replace("\t", "    ")) + "\n"


core, compositor = read("core.c"), read("compositor.py")
python_lines = sum(read(name).count("\n") for name in os.listdir(f"{HERE}/..") if name.endswith(".py"))
facts = {"Edition": EDITION, "CoreLines": core.count("\n"), "CompositorLines": compositor.count("\n"),
         "PythonLines": python_lines // 100 * 100, "Callbacks": sum("S.cb(" in line for line in core.split("\n")),
         "Keys": len(re.findall(r"^    \(.*\): lambda soul", read("rules.py"), re.M))}
if facts["Keys"] != 24:
    sys.exit(f"rules.py has {facts['Keys']} keys now: look at the table \"All keys\" in back.tex, in every language")
# a translation has the same headings, keys, pictures and pieces of code as the English text
SHAPE = r"\\(?:SoulSection|SoulChapter|SoulExcerpt|SoulFile|SoulPicture|SoulDiagram|SoulSee|key|begin)\b"
for language in sorted({"ja", "fr", "zh-Hans"} & set(os.listdir(HERE))):
    for name in sorted(n for n in os.listdir(f"{HERE}/en") if not n.startswith("fig-")):
        here, english = (len(re.findall(SHAPE, read(f"book/{one}/{name}"))) for one in (language, "en"))
        if here != english:
            sys.exit(f"{language}/{name}: {here} headings, keys, pictures and pieces of code; in English {english}")
write("facts.tex", "".join(f"\\newcommand\\Fact{name}{{{value}}}\n" for name, value in facts.items()))
write("dispatch.txt", python("compositor.py", "dispatch"))
write("event.txt", python("compositor.py", "event"))
write("kick.txt", python("compositor.py", "kick"))
write("keep.txt", python("compositor.py", "keep"))
write("serve.txt", python("compositor.py", "serve"))
write("become.txt", python("login.py", "become"))
write("reload.txt", between("compositor.py", "        for old, start in ((self, fresh)",
                            "                vars(old).setdefault(name, value)"))
write("check.txt", between("test/care.py", "    first = locker()", '    check("without its program it stays locked", '
                           'lambda: state()["locked"] and not tiles(inner))'))
write("arrows.txt", between("rules.py", '    (SUPER, "Left"): lambda',
                            '    (SUPER, "Down"): lambda soul: soul.arrow("down"),')
      + "\n" + re.search(r"^GAP = \d+", read("rules.py"), re.M)[0] + "\n")
write("soul_dispatch.txt", between("core.c", "void soul_dispatch", "}"))
write("pointer_moved.txt", between("core.c", "static void pointer_moved", "\t}"))
print(facts)
