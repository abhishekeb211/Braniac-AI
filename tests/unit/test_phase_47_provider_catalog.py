from config.settings import Settings
from market_ai.data.sources.provider_catalog import (
    administratively_disabled_tools,
    architecture_recommendations,
    capability_summary,
    disable_tool,
    enable_tool,
    quick_install_profiles,
    reset_administrative_overrides,
    tool_catalog,
    tool_capabilities,
    tools_by_phase,
)
from services.api.routers.providers import CapabilityManageRequest, manage_provider_capability, providers_capabilities


def test_provider_catalog_has_40_plus_tools():
    tools = tool_catalog()
    assert len(tools) >= 40

    names = {tool.name for tool in tools}
    assert "yfinance" in names
    assert "nsetools" in names
    assert "ccxt" in names
    assert "vectorbt" in names
    assert "plotly" in names


def test_provider_catalog_phase_mapping_exists_for_47_to_50():
    for phase in (47, 48, 49, 50):
        mapped = tools_by_phase(phase)
        assert mapped, f"phase {phase} should include at least one tool"


def test_quick_profiles_and_architecture_recommendations_are_available():
    profiles = quick_install_profiles()
    assert "just_start" in profiles
    assert "production" in profiles

    architecture = architecture_recommendations()
    assert "personal" in architecture
    assert "serious" in architecture
    assert "production" in architecture


def test_tool_capabilities_fail_closed_for_missing_credentials(monkeypatch):
    monkeypatch.setattr(
        "market_ai.data.sources.provider_catalog._is_package_available",
        lambda _name: True,
    )
    settings = Settings(alpha_vantage_api_key="")

    capabilities = tool_capabilities(settings)
    alpha = next(item for item in capabilities if item["name"] == "alpha-vantage")

    assert alpha["package_available"] is True
    assert alpha["requires_credentials"] is True
    assert alpha["configured"] is False
    assert alpha["enabled"] is False


def test_tool_capabilities_enable_when_credentials_present(monkeypatch):
    monkeypatch.setattr(
        "market_ai.data.sources.provider_catalog._is_package_available",
        lambda _name: True,
    )
    settings = Settings(alpha_vantage_api_key="demo")

    capabilities = tool_capabilities(settings)
    alpha = next(item for item in capabilities if item["name"] == "alpha-vantage")

    assert alpha["configured"] is True
    assert alpha["enabled"] is True


def test_capability_summary_counts():
    summary = capability_summary(
        [
            {
                "enabled": True,
                "package_available": True,
                "requires_credentials": False,
                "configured": True,
            },
            {
                "enabled": False,
                "package_available": False,
                "requires_credentials": False,
                "configured": False,
            },
            {
                "enabled": False,
                "package_available": True,
                "requires_credentials": True,
                "configured": False,
            },
        ]
    )

    assert summary == {
        "total": 3,
        "enabled": 1,
        "missing_package": 1,
        "missing_credentials": 1,
    }


def test_providers_capabilities_route_filters_enabled_only(monkeypatch):
    monkeypatch.setattr(
        "services.api.routers.providers.tool_capabilities",
        lambda: [
            {"name": "a", "enabled": True, "package_available": True, "requires_credentials": False, "configured": True},
            {"name": "b", "enabled": False, "package_available": True, "requires_credentials": True, "configured": False},
        ],
    )

    response = providers_capabilities(include_disabled=False)
    if hasattr(response, "__await__"):
        import asyncio

        response = asyncio.run(response)

    assert response["summary"]["total"] == 1
    assert len(response["providers"]) == 1
    assert response["providers"][0]["name"] == "a"


def test_administrative_disable_forces_provider_unavailable(monkeypatch):
    reset_administrative_overrides()
    monkeypatch.setattr(
        "market_ai.data.sources.provider_catalog._is_package_available",
        lambda _name: True,
    )
    settings = Settings(alpha_vantage_api_key="demo")

    disable_tool("alpha-vantage")
    capabilities = tool_capabilities(settings)
    alpha = next(item for item in capabilities if item["name"] == "alpha-vantage")

    assert alpha["base_enabled"] is True
    assert alpha["administratively_disabled"] is True
    assert alpha["enabled"] is False

    enable_tool("alpha-vantage")
    capabilities = tool_capabilities(settings)
    alpha = next(item for item in capabilities if item["name"] == "alpha-vantage")
    assert alpha["administratively_disabled"] is False
    assert alpha["enabled"] is True
    assert "alpha-vantage" not in administratively_disabled_tools()
    reset_administrative_overrides()


def test_manage_provider_capability_endpoint_disables_provider(monkeypatch):
    reset_administrative_overrides()
    monkeypatch.setattr(
        "market_ai.data.sources.provider_catalog._is_package_available",
        lambda _name: True,
    )
    monkeypatch.setattr("services.api.routers.providers.tool_capabilities", lambda: [
        {
            "name": "alpha-vantage",
            "enabled": False,
            "base_enabled": True,
            "administratively_disabled": True,
            "package_available": True,
            "requires_credentials": True,
            "configured": True,
        }
    ])

    class _Admin:
        username = "admin"

    payload = CapabilityManageRequest(provider="alpha-vantage", action="disable", reason="maintenance")
    response = manage_provider_capability(payload=payload, current_user=_Admin())
    if hasattr(response, "__await__"):
        import asyncio

        response = asyncio.run(response)

    assert response.provider == "alpha-vantage"
    assert response.action == "disable"
    assert response.administratively_disabled is True
    assert response.effective_enabled is False
    reset_administrative_overrides()
