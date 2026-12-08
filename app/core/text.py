_BULLET_CHARS = "\u2022\u00b7-* "


def clip(text: str, limit: int, *, at_word: bool = False) -> str:
    """줄바꿈과 연속 공백을 한 칸으로 합친 뒤 limit 글자까지만 남긴다.

    at_word=True면 단어 중간에서 잘리지 않도록 마지막 띄어쓰기 앞에서 자른다.
    (띄어쓰기가 없는 긴 단어 하나뿐이면 그냥 limit 글자에서 자름)
    """
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    cut = normalized[:limit]
    if at_word and normalized[limit] != " " and " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip()


def clip_items(items: list[str], max_items: int, item_limit: int) -> list[str]:
    """목록 정리: 글머리 기호와 끝 마침표 제거, 단어 단위로 자르기, 빈 항목과 중복 제거, max_items개까지."""
    result: list[str] = []
    for item in items:
        text = " ".join(item.split()).lstrip(_BULLET_CHARS).rstrip(".")
        text = clip(text, item_limit, at_word=True)
        if text and text not in result:
            result.append(text)
    return result[:max_items]

def clip_list(items: list[str], max_items: int, item_limit: int) -> list[str]:
    """빈 항목은 빼고, 각 항목을 item_limit 글자로 자른 뒤 max_items개까지만 남긴다."""
    clipped = [clip(item, item_limit) for item in items]
    return [item for item in clipped if item][:max_items]
