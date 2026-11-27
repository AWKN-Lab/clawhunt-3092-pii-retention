"""前端入口：/privacy 页提供「申请删除我的信息」入口。

任务描述逐字：/privacy 页面提供「申请删除我的信息」入口，填写手机号
并通过短信验证码验证后调用 POST /api/site/privacy/erasure-requests。
"""

import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIVACY_HTML = os.path.join(ROOT, "web", "privacy.html")


def _html() -> str:
    with open(PRIVACY_HTML, encoding="utf-8") as f:
        return f.read()


def test_privacy_page_has_erasure_entry():
    html = _html()
    assert "申请删除我的信息" in html
    assert 'name="mobile"' in html
    assert 'name="sms_code"' in html


def test_privacy_page_calls_erasure_endpoint():
    html = _html()
    assert "/api/site/privacy/erasure-requests" in html
    assert '"POST"' in html
