import re

_MARKDOWN_SPECIALS = re.compile(r"([\\`*_{}\[\]()#+\-.!|>~$<])")


def plain(text: str) -> str:
    """Show text literally. Escaping markdown stops links, images and formatting from being
    interpreted. An image URL in a model answer would make the browser contact another site."""
    return _MARKDOWN_SPECIALS.sub(r"\\\1", text)