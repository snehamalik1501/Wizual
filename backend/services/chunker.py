from .settings import SIZE, OVERLAP


def chunks(pages, tokenizer, size=SIZE):
    for number, text in pages:
        offsets = tokenizer(text, add_special_tokens=False, truncation=False,
                            return_offsets_mapping=True, verbose=False)["offset_mapping"]
        for start in range(0, len(offsets), size - OVERLAP):
            end = min(start + size, len(offsets))
            yield number, text[offsets[start][0]:offsets[end - 1][1]]
            if end == len(offsets):
                break
