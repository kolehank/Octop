"""Unit tests for search-provider HTTP probes."""

from __future__ import annotations

import json

import httpx
import pytest

from octop.infra.utils import search_probe


def _patch_client(monkeypatch: pytest.MonkeyPatch, handler: httpx.MockTransport) -> None:
    real = httpx.AsyncClient

    def factory(*args: object, **kwargs: object) -> httpx.AsyncClient:
        kwargs = dict(kwargs)
        kwargs["transport"] = handler
        return real(*args, **kwargs)

    monkeypatch.setattr(search_probe.httpx, "AsyncClient", factory)


@pytest.mark.asyncio
async def test_unknown_provider() -> None:
    result = await search_probe.probe_search_provider("nope", {})
    assert result["success"] is False
    assert result["error_type"] == "invalid_config"
    assert result["provider_id"] == "nope"


@pytest.mark.asyncio
async def test_unknown_provider_includes_removed_legacy_ids() -> None:
    # brave / google were removed; probing them must report invalid_config.
    for legacy in ("brave", "google"):
        result = await search_probe.probe_search_provider(legacy, {})
        assert result["success"] is False
        assert result["error_type"] == "invalid_config"


@pytest.mark.asyncio
async def test_tavily_missing_key() -> None:
    result = await search_probe.probe_search_provider("tavily", {})
    assert result["success"] is False
    assert result["error_type"] == "invalid_config"
    assert "TAVILY_API_KEY" in (result.get("error") or "")


@pytest.mark.asyncio
async def test_doubao_missing_key() -> None:
    result = await search_probe.probe_search_provider("doubao", {})
    assert result["success"] is False
    assert result["error_type"] == "invalid_config"
    assert "DOUBAO_SEARCH_API_KEY" in (result.get("error") or "")


@pytest.mark.asyncio
async def test_deepseek_missing_key() -> None:
    result = await search_probe.probe_search_provider("deepseek", {})
    assert result["success"] is False
    assert result["error_type"] == "invalid_config"
    assert "DEEPSEEK_API_KEY" in (result.get("error") or "")


@pytest.mark.asyncio
async def test_exa_missing_key() -> None:
    result = await search_probe.probe_search_provider("exa", {})
    assert result["success"] is False
    assert result["error_type"] == "invalid_config"
    assert "EXA_API_KEY" in (result.get("error") or "")


@pytest.mark.asyncio
async def test_tavily_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.tavily.com"
        assert request.headers.get("Authorization") == "Bearer tvly-test"
        return httpx.Response(200, json={"results": [{"url": "https://example.com"}]})

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "tavily",
        {"TAVILY_API_KEY": "tvly-test"},
    )
    assert result["success"] is True
    assert result["result_count"] == 1
    assert result["provider_id"] == "tavily"


@pytest.mark.asyncio
async def test_tavily_auth_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="invalid api key")

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "tavily",
        {"TAVILY_API_KEY": "bad"},
    )
    assert result["success"] is False
    assert result["error_type"] == "auth_error"


@pytest.mark.asyncio
async def test_doubao_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "open.feedcoopapi.com"
        assert request.url.path == "/search_api/global_search"
        assert request.headers.get("Authorization") == "Bearer doubao-key"
        body = request.read()
        assert b'"SearchType"' in body
        return httpx.Response(
            200,
            json={
                "ResponseMetadata": {"RequestId": "r1"},
                "Result": {
                    "TotalDocCount": 1,
                    "ErrorCode": 0,
                    "ErrorMsg": "",
                    "Documents": [
                        {"Title": "T", "Url": "https://example.com"},
                    ],
                },
            },
        )

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "doubao",
        {"DOUBAO_SEARCH_API_KEY": "doubao-key"},
    )
    assert result["success"] is True
    assert result["result_count"] == 1
    assert result["provider_id"] == "doubao"


@pytest.mark.asyncio
async def test_doubao_business_auth_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "ResponseMetadata": {"RequestId": "r2"},
                "Result": None,
                # API-layer error rides HTTP 200.
            }
            | {
                "ResponseMetadata": {
                    "RequestId": "r2",
                    "Error": {"Code": "700901", "Message": "APIKey invalid"},
                }
            },
        )

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "doubao",
        {"DOUBAO_SEARCH_API_KEY": "bad"},
    )
    assert result["success"] is False
    assert result["error_type"] == "auth_error"
    assert "700901" in (result.get("error") or "")


@pytest.mark.asyncio
async def test_doubao_quota_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "ResponseMetadata": {"RequestId": "r3"},
                "Result": {"ErrorCode": 10406, "ErrorMsg": "quota exhausted"},
            },
        )

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "doubao",
        {"DOUBAO_SEARCH_API_KEY": "key"},
    )
    assert result["success"] is False
    assert result["error_type"] == "auth_error"
    assert "10406" in (result.get("error") or "")


@pytest.mark.asyncio
async def test_deepseek_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.deepseek.com/v1/tools/search"
        assert request.headers.get("Authorization") == "Bearer deepseek-key"
        assert request.read()
        return httpx.Response(200, json={"results": [{"url": "https://example.com"}]})

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "deepseek",
        {"DEEPSEEK_API_KEY": "deepseek-key"},
    )
    assert result["success"] is True
    assert result["result_count"] == 1
    assert result["provider_id"] == "deepseek"


@pytest.mark.asyncio
async def test_kimi_auth_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="")

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider("kimi", {"MOONSHOT_API_KEY": "bad"})
    assert result["success"] is False
    assert result["error_type"] == "auth_error"


@pytest.mark.asyncio
@pytest.mark.asyncio
async def test_exa_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.exa.ai"
        assert request.url.path == "/search"
        assert request.headers.get("x-api-key") == "exa-key"
        return httpx.Response(
            200,
            json={"results": [{"title": "T", "url": "https://example.com"}]},
        )

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "exa",
        {"EXA_API_KEY": "exa-key"},
    )
    assert result["success"] is True
    assert result["result_count"] == 1
    assert result["provider_id"] == "exa"


@pytest.mark.parametrize(
    ("status", "error_type"),
    [(402, "insufficient_balance"), (429, "rate_limit")],
)
async def test_deepseek_actionable_errors(
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    error_type: str,
) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, text="probe failed")

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "deepseek",
        {"DEEPSEEK_API_KEY": "deepseek-key"},
    )
    assert result["success"] is False
    assert result["error_type"] == error_type


@pytest.mark.asyncio
async def test_yuanbao_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.wsa.cloud.tencent.com"
        assert request.url.path == "/SearchPro"
        assert request.headers.get("Authorization") == "Bearer sk-test"
        body = json.loads(request.content)
        assert body["Query"] == "octop connectivity probe"
        assert body["Cnt"] == 10
        return httpx.Response(
            200,
            json={"Response": {"Pages": ['{"title":"a"}', '{"title":"b"}']}},
        )

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "yuanbao",
        {"TENCENTCLOUD_WSA_APIKEY": "sk-test"},
    )
    assert result["success"] is True
    assert result["result_count"] == 2


@pytest.mark.asyncio
async def test_yuanbao_auth_error_in_body(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"Response": {"Error": {"Code": "UnauthorizedOperation", "Message": "bad key"}}},
        )

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "yuanbao",
        {"TENCENTCLOUD_WSA_APIKEY": "sk-bad"},
    )
    assert result["success"] is False
    assert result["error_type"] == "auth_error"


@pytest.mark.asyncio
@pytest.mark.parametrize("env_vars", [{}, {"MOONSHOT_API_KEY": "   "}])
async def test_kimi_missing_key(env_vars: dict[str, str]) -> None:
    result = await search_probe.probe_search_provider("kimi", env_vars)
    assert result["success"] is False
    assert result["error_type"] == "invalid_config"
    assert "MOONSHOT_API_KEY" in (result.get("error") or "")


@pytest.mark.asyncio
async def test_kimi_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        assert request.url == "https://api.moonshot.cn/v1/tools/search"
        assert request.headers.get("Authorization") == "Bearer kimi-key"
        assert request.headers.get("Content-Type") == "application/json"
        assert json.loads(request.content) == {
            "text_query": "octop connectivity probe",
            "limit": 1,
            "include_content": False,
        }
        return httpx.Response(200, json={"search_results": [{"url": "https://example.com"}]})

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "kimi",
        {"MOONSHOT_API_KEY": " kimi-key "},
    )
    assert seen == ["https://api.moonshot.cn/v1/tools/search"]
    assert result["success"] is True
    assert result["result_count"] == 1
    assert result["provider_id"] == "kimi"
    assert result["message"] == "Kimi search test successful"


@pytest.mark.asyncio
async def test_kimi_empty_results_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"search_results": []})

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "kimi",
        {"MOONSHOT_API_KEY": "kimi-key"},
    )
    assert result["success"] is True
    assert result["result_count"] == 0


@pytest.mark.asyncio
async def test_kimi_intl_region_calls_ai_endpoint_only(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        assert request.url == "https://api.moonshot.ai/v1/tools/search"
        assert request.headers.get("Authorization") == "Bearer intl-key"
        assert request.headers.get("Content-Type") == "application/json"
        assert json.loads(request.content) == {
            "text_query": "octop connectivity probe",
            "limit": 1,
            "include_content": False,
        }
        return httpx.Response(200, json={"search_results": [{"url": "https://example.com"}]})

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "kimi",
        {"MOONSHOT_API_KEY": "intl-key"},
        settings={"region": " INTL "},
    )
    assert seen == ["https://api.moonshot.ai/v1/tools/search"]
    assert result["success"] is True
    assert result["result_count"] == 1
    assert result["message"] == "Kimi search test successful"


@pytest.mark.asyncio
async def test_kimi_invalid_region_returns_invalid_config() -> None:
    result = await search_probe.probe_search_provider(
        "kimi",
        {"MOONSHOT_API_KEY": "kimi-key"},
        settings={"region": "eu"},
    )
    assert result["success"] is False
    assert result["error_type"] == "invalid_config"
    assert "region" in (result.get("error") or "")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("settings", "expected_url"),
    [
        (None, "https://api.moonshot.cn/v1/tools/search"),
        ({"region": "intl"}, "https://api.moonshot.ai/v1/tools/search"),
    ],
)
async def test_kimi_401_does_not_cross_region_retry(
    monkeypatch: pytest.MonkeyPatch,
    settings: dict[str, str] | None,
    expected_url: str,
) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(401, text="invalid auth")

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "kimi",
        {"MOONSHOT_API_KEY": "bad-kimi-key"},
        settings=settings,
    )
    assert seen == [expected_url]
    assert result["success"] is False
    assert result["error_type"] == "auth_error"
    assert "bad-kimi-key" not in (result.get("error") or "")


@pytest.mark.asyncio
async def test_kimi_network_error_redacts_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connect failed (sk-secret-kimi)", request=request)

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "kimi",
        {"MOONSHOT_API_KEY": "sk-secret-kimi"},
    )
    assert result["success"] is False
    assert "sk-secret-kimi" not in (result.get("error") or "")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error_type"),
    [(402, "insufficient_balance"), (403, "auth_error"), (429, "rate_limit")],
)
async def test_kimi_actionable_errors(
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    error_type: str,
) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(status, text="probe failed")

    _patch_client(monkeypatch, httpx.MockTransport(handler))
    result = await search_probe.probe_search_provider(
        "kimi",
        {"MOONSHOT_API_KEY": "kimi-key"},
    )
    assert seen == ["https://api.moonshot.cn/v1/tools/search"]
    assert result["success"] is False
    assert result["error_type"] == error_type
