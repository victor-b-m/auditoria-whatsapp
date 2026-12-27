from pathlib import Path

from audit import describe, extract, mask, normalize_br

FIX = Path(__file__).parent / "fixtures"


def test_normalize_adds_country_code():
    assert normalize_br("(62) 99627-2666") == "5562996272666"
    assert normalize_br("+55 11 98765-4321") == "5511987654321"
    assert normalize_br("123") is None


def test_mask_keeps_ddd_and_last_digits():
    assert mask("5562996272666") == "+55 62 ****-2666"


def test_numbers_shared_between_stores():
    r = extract((FIX / "saga_like.html").read_text())
    assert r["whatsapp_links"] == 3
    assert r["whatsapp_distinct"] == 2
    assert r["whatsapp_repeated"] == 1
    assert r["landlines_distinct"] == 2
    assert r["site_platform"] == ["DealerSpace"]
    assert r["chat_widgets"] == []
    assert describe(r) == "2 números de WhatsApp distintos, 1 se repite en más de un lugar; sin chat central detectado"


def test_single_number_with_chat():
    r = extract((FIX / "central_chat.html").read_text())
    assert r["whatsapp_distinct"] == 1
    assert r["chat_widgets"] == ["Tawk.to"]
    assert describe(r).startswith("Un solo número de WhatsApp")


def test_no_full_number_in_output():
    r = extract((FIX / "saga_like.html").read_text())
    assert "996272666" not in str(r)


def test_mention_without_number():
    r = extract("<html><body><button>Fale no WhatsApp</button></body></html>")
    assert r["whatsapp_distinct"] == 0
    assert describe(r).startswith("La página menciona WhatsApp")
