import re

from agent.db import ROOT


STOP_WORDS = {
    "что", "как", "для", "где", "когда", "можно", "нужно",
    "какие", "какой", "какая", "каких", "есть", "или", "это",
    "курс", "курса", "курсы", "курсов", "по", "на", "из", "не"
}

ALIASES = {
    "Python для анализа данных": "питон пайтон",
    "SQL с нуля": "sql postgres постгрес",
    "Docker и Kubernetes": "докер кубер кубернетес",
    "Машинное обучение": "ml машинное обучение",
    "Git для команды": "гит",
    "Разработка ИИ-агентов": "ai agents ии агенты",
    "Продвинутый Python": "питон пайтон",
    "LLM-инженерия": "llm llm engineering"
}


def words(text):
    tokens = re.findall(r"[a-zа-я0-9]+", text.lower().replace("ё", "е"))
    result = set()

    for word in tokens:
        if len(word) < 2 or word in STOP_WORDS:
            continue

        # Немного упрощаем учёт разных окончаний русских слов
        if re.fullmatch(r"[а-я]+", word) and len(word) > 4:
            word = word[:4]

        result.add(word)

    return result


def read_sections():
    sections = []

    for filename in ["rules.md", "courses.md"]:
        text = (ROOT / "shop" / filename).read_text(encoding="utf-8")
        parts = re.split(r"^## (.+)$", text, flags=re.MULTILINE)

        if filename == "rules.md":
            sections.append({
                "source": filename,
                "section": "Общие сведения",
                "text": parts[0].strip()
            })

        for i in range(1, len(parts), 2):
            sections.append({
                "source": filename,
                "section": parts[i].strip(),
                "text": parts[i + 1].strip()
            })

    return sections


def search_docs(query, limit=3):
    query_words = words(query)
    found = []

    for section in read_sections():
        title = section["section"]
        title_words = words(title + " " + ALIASES.get(title, ""))
        body_words = words(section["text"])

        # Совпадения в заголовке важнее совпадений в описании
        score = 3 * len(query_words & title_words)
        score += len(query_words & body_words)

        if score > 0:
            found.append((score, section))

    found.sort(key=lambda item: item[0], reverse=True)

    return [section for score, section in found[:limit]]
