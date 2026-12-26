import logging

from backend.logs import configure_logging, mask


def test_personal_data_is_masked():
    text = "GSTIN 36ABCDE1234F1Z5 mail a.b@shop.co.in call +91 98765 43210 id 1234 5678 9012"
    assert mask(text) == "GSTIN [gstin] mail [email] call [phone] id [id-number]"


def test_uvicorn_errors_are_masked(capsys):
    logging.getLogger("uvicorn.error").addHandler(logging.StreamHandler())
    configure_logging("INFO")
    logging.getLogger("uvicorn.error").error("failed for 36ABCDE1234F1Z5")
    output = capsys.readouterr().err
    assert "[gstin]" in output
    assert "36ABCDE1234F1Z5" not in output
