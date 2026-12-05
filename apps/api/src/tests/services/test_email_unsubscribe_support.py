"""Tests for the bulk-email support in the shared email plumbing.

Covers the layout's unsubscribe footer and ``send_message(headers=...)``.
Transactional mail (no unsubscribe URL) must carry no opt-out link.
"""

import re

from src.services.email.blocks import Paragraph
from src.services.email.layout import PLATFORM_BRAND, Email, render_html


def _email_layout(title, body, footer_note="", unsubscribe_url="", unsubscribe_label="Unsubscribe from these emails"):
    email = Email(subject=title, blocks=[Paragraph(body)], reason=footer_note, unsubscribe_url=unsubscribe_url,
                  unsubscribe_label=unsubscribe_label)
    return render_html(email, PLATFORM_BRAND, "team", "en")


class TestLayoutRegression:
    def test_no_unsubscribe_url_renders_no_opt_out(self):
        html = _email_layout("Title", "body", footer_note="A note")
        assert ">A note</p>" in html
        assert "unsubscribe" not in html.lower()


class TestUnsubscribeFooter:
    def test_unsubscribe_url_renders_a_link(self):
        html = _email_layout(
            "Title",
            "body",
            unsubscribe_url="https://app.test/api/v1/emails/unsubscribe?token=abc.def",
        )
        assert 'href="https://app.test/api/v1/emails/unsubscribe?token=abc.def"' in html
        assert "Unsubscribe from these emails" in html

    def test_note_and_unsubscribe_both_render(self):
        html = _email_layout(
            "Title",
            "body",
            footer_note="Because you're an admin.",
            unsubscribe_url="https://app.test/u?token=x",
        )
        assert "Because you&#x27;re an admin." in html
        assert "https://app.test/u?token=x" in html

    def test_url_and_label_are_escaped(self):
        html = _email_layout(
            "Title",
            "body",
            unsubscribe_url='https://app.test/u?t=x"><script>alert(1)</script>',
            unsubscribe_label="<b>Stop</b>",
        )
        assert "<script>" not in html
        assert "<b>Stop</b>" not in html
        assert "&lt;b&gt;Stop&lt;/b&gt;" in html

    def test_label_is_translatable(self):
        html = _email_layout(
            "Title",
            "body",
            unsubscribe_url="https://app.test/u?token=x",
            unsubscribe_label="Se désabonner de ces e-mails",
        )
        assert "Se désabonner de ces e-mails" in html


class TestSendEmailHeaders:
    def test_headers_reach_the_resend_payload(self, monkeypatch):
        from src.services.email import transport as email_utils

        captured = {}

        def fake_send(payload):
            captured.update(payload)
            return {"id": "sent"}

        monkeypatch.setattr(email_utils.resend.Emails, "send", staticmethod(fake_send))
        email_utils._send_email_resend(
            "STTI Hub <no-reply@test>",
            "user@test.com",
            "hi",
            "<p>hi</p>",
            _mailing(),
            {"List-Unsubscribe": "<https://app.test/u>"},
        )
        assert captured["headers"] == {"List-Unsubscribe": "<https://app.test/u>"}

    def test_no_headers_leaves_the_payload_unchanged(self, monkeypatch):
        from src.services.email import transport as email_utils

        captured = {}

        def fake_send(payload):
            captured.update(payload)
            return {"id": "sent"}

        monkeypatch.setattr(email_utils.resend.Emails, "send", staticmethod(fake_send))
        email_utils._send_email_resend(
            "STTI Hub <no-reply@test>", "user@test.com", "hi", "<p>hi</p>", _mailing()
        )
        assert "headers" not in captured

    def test_headers_reach_the_smtp_message(self, monkeypatch):
        from src.services.email import transport as email_utils

        sent = {}

        class FakeSMTP:
            def __init__(self, *a, **kw):
                pass

            def starttls(self):
                pass

            def login(self, *a):
                pass

            def sendmail(self, _from, _to, message):
                sent["message"] = message

            def quit(self):
                pass

        monkeypatch.setattr(email_utils.smtplib, "SMTP", FakeSMTP)
        email_utils._send_email_smtp(
            "STTI Hub <no-reply@test>",
            "user@test.com",
            "hi",
            "<p>hi</p>",
            _mailing(provider="smtp"),
            {
                "List-Unsubscribe": "<https://app.test/u>",
                "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
            },
        )
        assert "List-Unsubscribe: <https://app.test/u>" in sent["message"]
        assert "List-Unsubscribe-Post: List-Unsubscribe=One-Click" in sent["message"]

    def test_send_email_forwards_headers_to_the_provider(self, monkeypatch):
        from config.config import get_sttihub_config
        from src.services.email import transport as email_utils

        monkeypatch.setattr(get_sttihub_config().mailing_config, "resend_api_key", "test-key")

        captured = {}

        def fake_resend(sender, to, subject, body, mailing, headers=None, text=None):
            captured["headers"] = headers
            return {"id": "sent"}

        monkeypatch.setattr(email_utils, "_send_email_resend", fake_resend)
        email_utils.send_message(
            "user@test.com", "hi", "<p>hi</p>", headers={"List-Unsubscribe": "<x>"}
        )
        assert captured["headers"] == {"List-Unsubscribe": "<x>"}


def _mailing(provider: str = "resend"):
    from types import SimpleNamespace

    return SimpleNamespace(
        email_provider=provider,
        system_email_address="no-reply@test",
        resend_api_key="test-key",
        smtp_host="localhost",
        smtp_port=25,
        smtp_username="",
        smtp_password="",
        smtp_use_tls=False,
    )
