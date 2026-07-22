from pystractors.qa.ocr_quality import parse_pages, score_agreement, tokenize


def test_parse_pages_splits_on_markers():
    text = (
        "===== PDF_PAGE 1 =====\n"
        "prima pagina di testo\n"
        "===== PDF_PAGE 2 =====\n"
        "seconda pagina\ncon due righe\n"
    )
    pages = parse_pages(text)
    assert set(pages) == {1, 2}
    assert pages[1] == "prima pagina di testo"
    assert pages[2] == "seconda pagina\ncon due righe"


def test_parse_pages_empty_when_no_markers():
    assert parse_pages("testo senza marcatori") == {}


def test_tokenize_lowercases_and_strips_punctuation():
    assert tokenize("Reclami, guasti!") == ["reclami", "guasti"]


def test_score_agreement_identical_text():
    score = score_agreement("Servizio interrotto a Bari", "Servizio interrotto a Bari")
    assert score.jaccard == 1.0
    assert score.seq_ratio == 1.0


def test_score_agreement_disjoint_text():
    score = score_agreement("Servizio interrotto a Bari", "Tariffa aggiornata a Roma")
    assert score.jaccard < 0.3


def test_score_agreement_both_empty():
    score = score_agreement("", "")
    assert score.jaccard == 1.0
