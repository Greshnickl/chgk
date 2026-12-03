#!/usr/bin/env python3
"""
Парсер страниц iqga.me.
Возвращает список словарей:
  {question, answer, accept, comment, images}
"""

import re
import requests

MARKER_RE = re.compile(
    r'<div class="small">\s*Загрузка\.\.\.\s*</div>\s*</div></div>',
    re.S,
)

# Расширения, которые считаем «раздаткой»
FILE_EXT_RE = re.compile(
    r'\.(?:png|jpe?g|gif|svg|webp|pdf|bmp|tiff?)(?:\?|#|$)',
    re.I,
)


def strip_tags(html_fragment: str) -> str:
    """Убирает теги и декодирует базовые HTML-сущности."""
    text = re.sub(r"<br\s*/?>", "\n", html_fragment)
    text = re.sub(r"</p>\s*<p[^>]*>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = (text.replace("&nbsp;", " ")
                .replace("&quot;", '"')
                .replace("&laquo;", "«")
                .replace("&raquo;", "»")
                .replace("&amp;", "&")
                .replace("&lt;", "<")
                .replace("&gt;", ">"))
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln).strip()


def extract_field(answer_html: str, label: str) -> str:
    """
    Достаёт текст поля по метке <b>label:</b> ... до следующего <b>...</b>.
    label без двоеточия: "Ответ", "Зачет", "Комментарий".
    """
    variants = [label]
    if label.lower() == "зачет":
        variants = ["Зачет", "Зачёт"]
    label_alt = "|".join(re.escape(v) for v in variants)

    pattern = re.compile(
        rf"<b>\s*(?:{label_alt})\s*:\s*</b>(.*?)(?=<b>|$)",
        re.S | re.I,
    )
    m = pattern.search(answer_html)
    return strip_tags(m.group(1)) if m else ""


def extract_answer_block(chunk: str, num: str) -> str:
    """Возвращает внутренний HTML div ответа с учётом вложенности."""
    open_re = re.compile(
        rf'<div\b[^>]*class="answer[^"]*js-toggle-answer-{num}"[^>]*>',
        re.S,
    )
    om = open_re.search(chunk)
    if not om:
        return ""
    depth, pos = 1, om.end()
    tag_re = re.compile(r"</?div\b[^>]*>", re.S)
    while depth > 0:
        t = tag_re.search(chunk, pos)
        if not t:
            return ""
        depth += -1 if t.group(0).startswith("</") else 1
        pos = t.end()
        if depth == 0:
            return chunk[om.end():t.start()]
    return ""


def collect_files(html_fragment: str):
    """Возвращает список с ОДНОЙ (первой) ссылкой на файл или пустой список."""
    for attr in re.findall(r'(?:href|src)="([^"]+)"', html_fragment):
        if attr.startswith("data:"):
            continue
        if not FILE_EXT_RE.search(attr):
            continue
        if attr.startswith("//"):
            full = "https:" + attr
        elif attr.startswith("/"):
            full = "https://iqga.me" + attr
        elif attr.startswith("http"):
            full = attr
        else:
            full = "https://iqga.me/" + attr.lstrip("./")
        return [full]
    return []


def parse_page(url: str):
    """Скачивает страницу и возвращает список вопросов."""
    headers = {"User-Agent": "Mozilla/5.0 (compatible; ChgkParser/1.0)"}
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    html = resp.text

    parts = MARKER_RE.split(html)
    if len(parts) < 2:
        raise RuntimeError(
            "Маркер «Загрузка...» не найден — вероятно, вёрстка изменилась "
            "или ссылка ведёт не на страницу с вопросами."
        )

    results = []
    for chunk in parts[1:]:
        # Ссылка «Ответ» — по ней определяем номер и границу вопроса
        m_link = re.search(
            r'<span class="js answer-link" data-toggle="answer-(\d+)"[^>]*>Ответ</span>',
            chunk,
        )
        num = m_link.group(1) if m_link else None

        question_html = chunk[:m_link.start()] if m_link else chunk

        # Текст вопроса: все <p>, кроме «Раздаточный материал:» и пустых
        paragraphs = re.findall(r"<p[^>]*>(.*?)</p>", question_html, re.S)
        q_texts = []
        for p in paragraphs:
            plain = strip_tags(p)
            if plain.lower().startswith("раздаточный материал"):
                continue
            if plain:
                q_texts.append(plain)
        question = "\n".join(q_texts)

        # Раздатка: все файлы из фрагмента вопроса
        images = collect_files(question_html)

        # Ответ
        answer_html = extract_answer_block(chunk, num) if num else ""

        item = {
            "question": question,
            "answer":   extract_field(answer_html, "Ответ"),
            "accept":   extract_field(answer_html, "Зачет"),
            "comment":  extract_field(answer_html, "Комментарий"),
            "images":   images,
        }
        # Пропускаем запись, только если вообще ничего не нашли
        if any(v for k, v in item.items() if k != "images") or images:
            results.append(item)
    return results