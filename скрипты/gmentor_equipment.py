"""Карточка предмета GMentor. Примеры формата указаны в справка/gmentor/00-format.md."""
from html import escape
import re


def esc(text):
    return escape(str(text), quote=False)


def tag(name, value, indent="\t"):
    if value is None or value == "":
        return []
    return [f"{indent}<{name}>{esc(value)}</{name}>"]


def categories(items, indent="\t"):
    good = [c for c in items if c]
    if not good:
        return []
    out = [f"{indent}<categories>"]
    for c in good:
        out.append(f"{indent}\t<category>{esc(c)}</category>")
    out.append(f"{indent}</categories>")
    return out


def equipment(description, value=None, weight=None, tl=None, lc=None,
              notes=None, cats=(), reference=None, description_loc=None,
              blocks=()):
    """Общая обёртка предмета. Порядок полей — как в библиотеках Ментора."""
    out = ['<equipment version="3" state="not carried">']
    out += tag("description", description)
    out += tag("value", value)
    out += tag("weight", weight)
    out.append("\t<quantity>1</quantity>")
    out += tag("notes", notes)
    for block in blocks:
        out.append(block)
    out += tag("tech_level", tl)
    out += tag("legality_class", lc)
    out += categories(cats)
    out += tag("reference", reference)
    out += tag("description-loc", description_loc)
    out.append("</equipment>")
    return "\n".join(out)


def container(name, note, children, color=None):
    """Группа предметов. `color` — метка Ментора, необязательная."""
    out = ['<equipment_container version="3" open="no"'
           + (f' color="{color}"' if color is not None else "") + ">"]
    out += tag("description", name)
    out += tag("notes", note)
    out += children
    out.append("</equipment_container>")
    return out


def header(title, note):
    return ['<!--?xml version="1.0" encoding="UTF-8" ?-->',
            f"<name>{esc(title)}</name>",
            f"<notes>{esc(note)}</notes>",
            "<equipment_list>"]


def footer():
    return ["</equipment_list>"]


# GMentor разбирает числовой множитель и делитель внутри первого токена.
_DICE = r'\d+d(?:\d+)?(?:[+\-]\d+)?'


def damage_text(value):
    text = str(value)
    text = re.sub(r'\((' + _DICE + r')\)(?=\s*[x×*]\s*\d)', r'\1', text)
    text = re.sub(r'(' + _DICE + r')\s*[×*x]\s*(\d+(?:\.\d+)?)', r'\1x\2', text)
    return re.sub(r'(' + _DICE + r'(?:x[\d.]+)?)\s+\(([\d.]+)\)', r'\1(\2)', text)
