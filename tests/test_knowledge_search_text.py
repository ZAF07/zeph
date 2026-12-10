from companion.core.knowledge_retrieval import KnowledgeSearchText, casual_search_text


def test_meaning_is_they_mean_plus_the_latest_message_and_words_the_message_only() -> (
    None
):
    search = casual_search_text(
        "They hold their girlfriend to a standard they don't meet.", ["Hmm say more"]
    )

    assert search == KnowledgeSearchText(
        meaning="They hold their girlfriend to a standard they don't meet.\n"
        "Hmm say more",
        words="Hmm say more",
    )


def test_the_replied_to_text_is_searched_with_the_latest_message() -> None:
    search = casual_search_text(
        "They mean the plan to call mum.", ["call mum tonight?", "not yet"]
    )

    assert (
        search.meaning == "They mean the plan to call mum.\ncall mum tonight?\nnot yet"
    )
    assert search.words == "call mum tonight?\nnot yet"


def test_with_no_they_mean_the_latest_message_alone_is_searched() -> None:
    search = casual_search_text("", ["the 'i' was just a typo 😁"])

    assert search == KnowledgeSearchText(
        meaning="the 'i' was just a typo 😁", words="the 'i' was just a typo 😁"
    )


def test_a_blank_they_mean_is_left_out() -> None:
    assert casual_search_text("  ", ["hello"]).meaning == "hello"


def test_with_no_latest_message_nothing_is_searched_by_words() -> None:
    assert casual_search_text("They're saying hi.", []) == KnowledgeSearchText(
        meaning="They're saying hi.", words=""
    )
