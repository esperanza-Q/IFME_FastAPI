def clip(text: str, limit: int) -> str:
    normalized = " ".join(text.split())
    return normalized[:limit].rstrip()


def clip_list(items: list[str], max_items: int, item_limit: int) -> list[str]:
    clipped = [clip(item, item_limit) for item in items]
    return [item for item in clipped if item][:max_items]
