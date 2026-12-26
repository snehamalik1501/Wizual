from evaluation.study_report import assess


def test_verbatim_quote_is_not_enough():
    quote = "The Aster station stores 17 spare batteries."
    assert assess(quote, quote, 1)
    for altered in ["The Aster station stores 27 spare batteries.",
                    "The Aster station does not store 17 spare batteries.",
                    "The Birch station stores 17 spare batteries."]:
        assert not assess(altered, quote, 1)
    assert not assess(quote, "Its inspection day is Monday.", 1)
