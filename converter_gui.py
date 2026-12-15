# -*- coding: utf-8 -*-
"""Конвертер JSON <-> XML с оконным интерфейсом.

Учебный проект по практике УП.ПМ.04 (НПОУ «ЯКИТ», специальность 09.02.07).
Логика конвертера не зависит от графической библиотеки: tkinter
импортируется только при запуске окна, поэтому функции можно тестировать.
"""
import json, re, os
import xml.etree.ElementTree as XET

MAX_SIZE = 10 * 1024 * 1024  # 10 МБ


class ConversionError(Exception):
    """Ошибка преобразования: сообщение плюс номер строки и позиция в файле."""

    def __init__(self, message, line=None, column=None):
        self.message = message
        self.line = line
        self.column = column
        super().__init__(str(self))

    def __str__(self):
        place = f" (строка {self.line}, позиция {self.column})" if self.line else ""
        return self.message + place


# ---------- Внутренняя модель: str | int | float | bool | None | list | dict ----------

def infer_value(text):
    """Превращает строковое значение из XML в число или true/false.

    Строки с ведущим нулём (например, "007") остаются строками,
    чтобы не потерять данные."""
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?", text or ""):
        digits = text.lstrip("-")
        if len(digits) > 1 and digits[0] == "0" and "." not in text:
            return text
        return float(text) if "." in text or "e" in text.lower() else int(text)
    return text


def is_valid_tag(name):
    """Проверяет, можно ли использовать строку как имя тега XML."""
    return bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", name or ""))


def scalar_to_text(value):
    """Значение модели -> текст для XML (true/false вместо True/False)."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return ""
    return str(value)


def escape_xml(text):
    """Экранирует спецсимволы в тексте и значениях атрибутов."""
    return (text.replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace('"', "&quot;"))


def attrs_str(attrs):
    if not attrs:
        return ""
    return " " + " ".join(f'{k}="{escape_xml(scalar_to_text(v))}"'
                          for k, v in attrs.items())


# ---------- Формат XML: parse и serialize ----------

def xml_to_value(elem):
    """Разбор элемента XML в значение внутренней модели.

    Атрибуты получают префикс @_, текст элемента со вложенными
    тегами записывается ключом #text."""
    attrs = {f"@_{k}": infer_value(v) for k, v in elem.attrib.items()}
    children = list(elem)

    if not children:
        value = infer_value((elem.text or "").strip())
        if attrs:
            return attrs if value == "" else {**attrs, "#text": value}
        return value

    # Элемент, состоящий только из дочерних тегов item, сворачивается
    # в массив (item - служебное имя элемента массива)
    if (children and not attrs and not (elem.text or "").strip()
            and all(ch.tag == "item" for ch in children)):
        return [xml_to_value(ch) for ch in children]

    obj = attrs
    groups = {}
    for ch in children:
        groups.setdefault(ch.tag, []).append(ch)
    for tag, els in groups.items():
        obj[tag] = xml_to_value(els[0]) if len(els) == 1 else [xml_to_value(e) for e in els]
    if (elem.text or "").strip():
        obj["#text"] = infer_value(elem.text.strip())
    return obj


def parse_xml(text):
    try:
        root = XET.fromstring(text)
    except XET.ParseError as e:
        return ConversionError(f"Ошибка разбора XML: {e.msg}", e.position[0], e.position[1])
    return {root.tag: xml_to_value(root)}


def value_to_xml(tag, value, indent, out, top=False):
    pad = "  " * indent
    # Массив: на верхнем уровне - тег-обёртка с элементами item,
    # внутри объекта - повторяющиеся теги с исходным именем
    if isinstance(value, list):
        if top:
            out.append(f"{pad}<{tag}>")
            for item in value:
                value_to_xml("item", item, indent + 1, out)
            out.append(f"{pad}</{tag}>")
        else:
            for item in value:
                value_to_xml(tag, item, indent, out)
        return
    # Недопустимое имя тега заменяется на item
    if not is_valid_tag(tag):
        tag = "item"
    if isinstance(value, dict):
        attrs = {k[2:]: v for k, v in value.items() if k.startswith("@_")}
        children = {k: v for k, v in value.items()
                    if not k.startswith("@_") and k != "#text"}
        text = scalar_to_text(value.get("#text", ""))
        head = f"{pad}<{tag}{attrs_str(attrs)}"
        if children:
            out.append(head + ">")
            if text:
                out.append(f"{pad}  {escape_xml(text)}")
            for k, v in children.items():
                value_to_xml(k, v, indent + 1, out, top=False)
            out.append(f"{pad}</{tag}>")
        else:
            inner = f" {escape_xml(text)}" if text else ""
            out.append(head + (f">{inner}</{tag}>" if inner else " />"))
    elif value is None:
        out.append(f"{pad}<{tag}></{tag}>")
    else:
        out.append(f"{pad}<{tag}>{escape_xml(scalar_to_text(value))}</{tag}>")


def serialize_xml(data):
    # Единственный корневой элемент обязателен: всё, что не словарь
    # из одного ключа, оборачивается в root
    if not isinstance(data, dict) or len(data) != 1:
        data = {"root": data}
    out = ['<?xml version="1.0" encoding="UTF-8"?>']
    tag = next(iter(data))
    value_to_xml(tag, data[tag], 0, out, top=True)
    return "\n".join(out) + "\n"


def unwrap_root(value):
    """Служебная обёртка корневого массива root/item убирается."""
    if (isinstance(value, dict) and list(value) == ["root"]
            and isinstance(value["root"], list)):
        return value["root"]
    return value


# ---------- Формат JSON: parse и serialize ----------

def parse_json(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        line = text.count("\n", 0, e.pos) + 1
        column = e.pos - text.rfind("\n", 0, e.pos)
        return ConversionError(f"Ошибка разбора JSON: {e.msg}", line, column)


def serialize_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


# ---------- Ядро ----------

def convert(text, source_format, target_format):
    """Главная функция: текст и два формата -> текст результата или ошибка."""
    if len(text) > MAX_SIZE:
        return ConversionError("Размер файла превышает 10 МБ")
    if not text.strip():
        return ConversionError("Файл пуст")

    parse = {"json": parse_json, "xml": parse_xml}[source_format]
    data = parse(text)
    if isinstance(data, ConversionError):
        return data

    if source_format == "xml":
        data = unwrap_root(data)

    serialize = {"json": serialize_json, "xml": serialize_xml}[target_format]
    return serialize(data)


def detect_format(filename=None, text=""):
    """Определяет формат по расширению файла, иначе по содержимому."""
    ext = (filename.rsplit(".", 1)[-1].lower()
           if filename and "." in filename else "")
    if ext == "json":
        return "json"
    if ext == "xml":
        return "xml"
    head = text.lstrip()[:1]
    if head == "<":
        return "xml"
    if head in "{[":
        return "json"
    raise ConversionError("Не удалось определить формат файла")


# ---------- Оконный интерфейс ----------
# tkinter импортируется только при запуске окна, чтобы логику
# конвертера можно было тестировать без графической среды.

def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox

    win = tk.Tk()
    win.title("Конвертер JSON <-> XML")
    win.geometry("560x210")
    win.resizable(False, False)

    # Поле выбора файла (только для чтения) и кнопка обзора
    top = tk.Frame(win)
    top.pack(fill="x", padx=12, pady=(14, 6))
    path_var = tk.StringVar()
    entry = tk.Entry(top, textvariable=path_var, state="readonly", width=52)
    entry.pack(side="left", fill="x", expand=True)

    def browse():
        name = filedialog.askopenfilename(
            title="Выберите файл",
            filetypes=[("JSON и XML", "*.json *.xml"), ("Все файлы", "*.*")])
        if name:
            path_var.set(name)
            status.config(text="")

    tk.Button(top, text="Обзор...", command=browse, width=10).pack(side="left", padx=(8, 0))

    # Кнопка запуска преобразования
    def do_convert():
        path = path_var.get().strip()
        if not path:
            messagebox.showwarning("Конвертер", "Сначала выберите файл.")
            return
        try:
            with open(path, encoding="utf-8-sig") as f:
                text = f.read()
        except OSError as e:
            messagebox.showerror("Конвертер", f"Не удалось прочитать файл:\n{e}")
            return
        try:
            source = detect_format(path, text)
        except ConversionError as e:
            messagebox.showerror("Конвертер", str(e))
            return
        # Автоопределение направления: XML -> JSON и наоборот
        target = "xml" if source == "json" else "json"

        result = convert(text, source, target)
        if isinstance(result, ConversionError):
            messagebox.showerror("Конвертер", str(result))
            return

        # Итоговый файл сохраняется рядом с исходным, расширение меняется
        base, _ = os.path.splitext(path)
        out_path = f"{base}.{target}"
        try:
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(result)
        except OSError as e:
            messagebox.showerror("Конвертер", f"Не удалось сохранить файл:\n{e}")
            return
        status.config(text=f"Файл {os.path.basename(path)} конвертирован "
                           f"в файл {os.path.basename(out_path)}\n"
                           f"Расположение: {out_path}", fg="#1a7f37")

    tk.Button(win, text="Конвертировать", command=do_convert, width=18,
              font=("Arial", 11, "bold")).pack(pady=8)

    # Строка результата / сообщения об ошибке
    status = tk.Label(win, text="", justify="left", anchor="w", wraplength=520)
    status.pack(fill="x", padx=12, pady=(2, 10))

    win.mainloop()


if __name__ == "__main__":
    run_gui()
